from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from database import (db, Examination, Slot, Booking, Evaluation, EvaluationScore,
                      LIVE, live_count, check_slot, slot_creation_open)
from routes import login_required, get_current_user

bp = Blueprint('examiner', __name__, url_prefix='/examiner')


def my_exam_or_403(exam_id):
    """an examiner can open only the examinations assigned to him/her"""
    exam = db.get_or_404(Examination, exam_id)
    if exam not in get_current_user().assigned_exams:
        abort(403)
    return exam


def my_slot_or_403(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    if slot.examiner_id != get_current_user().id:
        abort(403)
    return slot


# ======================================================== home
@bp.route('/')
@login_required('examiner')
def dashboard():
    user = get_current_user()
    # students who booked a slot of this examiner
    bookings = Booking.query.join(Slot, Booking.slot_id == Slot.id) \
        .filter(Slot.examiner_id == user.id, Booking.status.in_(LIVE)) \
        .order_by(Slot.slot_date, Slot.start_time).all()
    stats = {'exams': len(user.assigned_exams), 'slots': len(user.slots), 'students': len(bookings),
             'to_mark': len([b for b in bookings if b.status == 'Booked'])}
    return render_template('examiner/dashboard.html', stats=stats, bookings=bookings)


@bp.route('/exams')
@login_required('examiner')
def exams():
    return render_template('examiner/exams.html', exams=get_current_user().assigned_exams)


@bp.route('/slots')
@login_required('examiner')
def slots():
    mine = Slot.query.filter_by(examiner_id=get_current_user().id).order_by(Slot.slot_date, Slot.start_time).all()
    return render_template('examiner/slots.html', slots=mine)


# ======================================================== availability = add slots for one exam
@bp.route('/examinations/<int:exam_id>/availability', methods=['GET', 'POST'])
@login_required('examiner')
def availability(exam_id):
    user = get_current_user()
    exam = my_exam_or_403(exam_id)

    if request.method == 'POST':
        if not slot_creation_open(exam):
            flash('Slot creation is not open for this examination', 'danger')
        else:
            data, error = check_slot(request.form, user.id)
            if error:
                flash(error, 'danger')
            else:
                db.session.add(Slot(examination_id=exam.id, examiner_id=user.id, slot_date=data['slot_date'],
                                    start_time=data['start_time'], end_time=data['end_time'],
                                    capacity=data['capacity'], available=data['capacity']))
                db.session.commit()
                flash('Slot added successfully', 'success')
                return redirect(url_for('examiner.availability', exam_id=exam.id))

    mine = Slot.query.filter_by(examination_id=exam.id, examiner_id=user.id) \
        .order_by(Slot.slot_date, Slot.start_time).all()
    return render_template('examiner/availability.html', exam=exam, slots=mine, values=request.form)


@bp.route('/slots/<int:slot_id>/edit', methods=['GET', 'POST'])
@login_required('examiner')
def slot_edit(slot_id):
    slot = my_slot_or_403(slot_id)
    exam = slot.examination
    back = url_for('examiner.slots')

    if not slot_creation_open(exam) or live_count(slot) > 0:
        flash('This slot can no longer be changed', 'danger')
        return redirect(back)

    values = {'slot_date': slot.slot_date.isoformat(), 'start_time': slot.start_time.strftime('%H:%M'),
              'end_time': slot.end_time.strftime('%H:%M'), 'capacity': slot.capacity}
    if request.method == 'POST':
        values = request.form
        data, error = check_slot(request.form, slot.examiner_id, slot)
        if error:
            flash(error, 'danger')
        else:
            slot.slot_date, slot.start_time = data['slot_date'], data['start_time']
            slot.end_time, slot.capacity, slot.available = data['end_time'], data['capacity'], data['capacity']
            db.session.commit()
            flash('Slot updated successfully', 'success')
            return redirect(back)
    return render_template('slot_form.html', exam=exam, slot=slot, values=values, is_admin=False, back=back)


@bp.route('/slots/<int:slot_id>/delete', methods=['POST'])
@login_required('examiner')
def slot_delete(slot_id):
    slot = my_slot_or_403(slot_id)
    if not slot_creation_open(slot.examination) or live_count(slot) > 0:
        flash('This slot can no longer be removed', 'danger')
    else:
        db.session.delete(slot)
        db.session.commit()
        flash('Slot removed successfully', 'success')
    return redirect(url_for('examiner.slots'))


# ======================================================== give marks (rubrics) to a student
@bp.route('/bookings/<int:booking_id>/evaluate', methods=['GET', 'POST'])
@login_required('examiner')
def evaluate(booking_id):
    user = get_current_user()
    booking = db.get_or_404(Booking, booking_id)
    exam = booking.examination
    rubrics = exam.rubrics

    if booking.slot.examiner_id != user.id or booking.status not in LIVE:
        abort(403)
    if booking.slot.slot_date > date.today():
        flash('You can give marks only on or after the exam day', 'danger')
        return redirect(url_for('examiner.dashboard'))
    if not rubrics:
        flash('The admin has not added marking criteria for this exam yet', 'danger')
        return redirect(url_for('examiner.dashboard'))

    locked = exam.result_published
    evaluation = booking.evaluation
    marks = {s.rubric_id: s.marks for s in evaluation.scores} if evaluation else {}
    remarks = (evaluation.remarks or '') if evaluation else ''

    if request.method == 'POST':
        remarks = request.form.get('remarks', '').strip()
        scores, error = {}, None
        for r in rubrics:
            marks[r.id] = request.form.get('marks_%d' % r.id, '')      # keep what was typed
            try:
                value = float(marks[r.id])
            except ValueError:
                value = -1
            if value < 0 or value > r.max_marks:
                error = 'Marks of "%s" must be between 0 and %g' % (r.criterion, r.max_marks)
            scores[r.id] = value

        if locked:
            flash('Results are published, so the marks are locked', 'danger')
        elif error:
            flash(error, 'danger')
        else:
            # total = (marks / criteria max) x weightage, scaled to the exam's maximum marks
            weight_sum = sum(r.weightage for r in rubrics)
            if weight_sum > 0:
                part = sum(scores[r.id] / r.max_marks * r.weightage for r in rubrics) / weight_sum
            else:
                part = sum(scores[r.id] / r.max_marks for r in rubrics) / len(rubrics)
            total = round(part * exam.max_marks, 2)

            if evaluation is None:
                evaluation = Evaluation(booking_id=booking.id, examiner_id=user.id, total_marks=total)
                db.session.add(evaluation)
                db.session.flush()
            else:
                EvaluationScore.query.filter_by(evaluation_id=evaluation.id).delete()
            evaluation.total_marks = total
            evaluation.remarks = remarks
            for r in rubrics:
                db.session.add(EvaluationScore(evaluation_id=evaluation.id, rubric_id=r.id, marks=scores[r.id]))
            booking.status = 'Completed'
            db.session.commit()
            flash('Marks saved successfully (%g / %g)' % (total, exam.max_marks), 'success')
            return redirect(url_for('examiner.dashboard'))

    return render_template('examiner/evaluate.html', booking=booking, exam=exam, rubrics=rubrics,
                           marks=marks, remarks=remarks, locked=locked)
