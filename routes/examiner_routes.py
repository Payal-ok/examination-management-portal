from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import db, Exam, Slot, Booking, Score
from rules import parse_date, parse_time, open_for, removable, check_slot, can_evaluate, check_marks
from routes.routes import role_required, f

bp = Blueprint('examiner', __name__, url_prefix='/examiner')


@bp.route('/')
@role_required('examiner')
def dashboard(me):
    my_slots = Slot.query.filter_by(examiner_id=me.id).all()
    booked = [b for s in my_slots for b in s.bookings if b.status in ('Booked', 'Completed')]
    pending = [b for b in booked if b.status == 'Booked']
    return render_template('examiner/dashboard.html', exams=Exam.query.filter(Exam.status != 'Draft').all(),
                           slots=my_slots, nb=len(booked), pending=pending)


@bp.route('/slots', defaults={'sid': None}, methods=['GET', 'POST'])
@bp.route('/slots/<int:sid>', methods=['GET', 'POST'])
@role_required('examiner')
def slots(me, sid):
    s = db.session.get(Slot, sid) if sid else None
    if s and s.examiner_id != me.id:
        return redirect(url_for('examiner.slots'))
    if request.method == 'POST':
        exam = db.session.get(Exam, int(f('exam_id')))
        day, start, end, cap = parse_date(f('date')), parse_time(f('start_time')), parse_time(f('end_time')), int(f('capacity') or 0)
        error = check_slot(exam, day, start, end, cap, s)
        if error:
            flash(error, 'danger')
        else:
            s = s or Slot(examiner_id=me.id)
            s.exam_id, s.date, s.start_time, s.end_time, s.capacity = exam.id, day, start, end, cap
            db.session.add(s)
            db.session.commit()
            s.refresh()
            db.session.commit()
            return redirect(url_for('examiner.slots'))
    open_exams = [e for e in Exam.query.all() if open_for(e, 'slot')]
    if s and s.exam not in open_exams:
        open_exams.append(s.exam)
    return render_template('examiner/slots.html', s=s, exams=open_exams, items=Slot.query.filter_by(examiner_id=me.id).all(),
                           periods=Exam.query.filter(Exam.status != 'Draft').all())


@bp.route('/slots/<int:sid>/delete', methods=['POST'])
@role_required('examiner')
def del_slot(me, sid):
    s = db.get_or_404(Slot, sid)
    if s.examiner_id == me.id and removable(s) and not s.bookings:
        db.session.delete(s)
        db.session.commit()
    else:
        flash('This slot cannot be removed (the slot creation deadline has passed).', 'danger')
    return redirect(url_for('examiner.slots'))


@bp.route('/bookings')
@role_required('examiner')
def bookings(me):
    items = Booking.query.join(Slot).filter(Slot.examiner_id == me.id, Booking.status != 'Cancelled').all()
    return render_template('examiner/bookings.html', items=items)


@bp.route('/evaluate/<int:bid>', methods=['GET', 'POST'])
@role_required('examiner')
def evaluate(me, bid):
    b = db.session.get(Booking, bid)
    if not can_evaluate(me, b):
        flash('You cannot evaluate this booking.', 'danger')
        return redirect(url_for('examiner.dashboard'))
    rubrics = b.slot.exam.rubrics
    if request.method == 'POST':
        marks = {r.id: float(f('r%d' % r.id) or 0) for r in rubrics}
        error = check_marks(rubrics, marks)
        if error:
            flash(error, 'danger')
        else:
            Score.query.filter_by(booking_id=b.id).delete()
            for r in rubrics:
                db.session.add(Score(booking_id=b.id, rubric_id=r.id, marks=marks[r.id]))
            b.total, b.remarks, b.status = sum(marks.values()), f('remarks'), 'Completed'
            db.session.commit()
            return redirect(url_for('examiner.bookings'))
    return render_template('examiner/evaluate.html', b=b, rubrics=rubrics, done={s.rubric_id: s.marks for s in b.scores})
