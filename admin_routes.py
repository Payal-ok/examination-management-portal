from flask import Blueprint, render_template, request, redirect, url_for, flash
from sqlalchemy import or_
from database import (db, User, Course, Examination, Rubric, Slot, Booking, Evaluation,
                      live_count, refresh_slot, check_slot, parse_date)
from routes import login_required

bp = Blueprint('admin', __name__, url_prefix='/admin')

EXAM_TYPES = ['Viva', 'Practical', 'Project Demo', 'Assessment']
EXAM_STATUSES = ['Draft', 'Slot Creation', 'Booking Open', 'Closed']
DATE_FIELDS = ['slot_create_start', 'slot_create_end', 'book_start', 'book_end']


# ======================================================== dashboard
@bp.route('/')
@login_required('admin')
def dashboard():
    counts = {'courses': Course.query.count(), 'exams': Examination.query.count(),
              'examiners': User.query.filter_by(role='examiner').count(),
              'students': User.query.filter_by(role='student').count(),
              'bookings': Booking.query.count()}
    pending = User.query.filter_by(role='examiner', status='pending').all()
    return render_template('admin/dashboard.html', counts=counts, pending=pending)


# ======================================================== courses
@bp.route('/courses')
@login_required('admin')
def courses():
    return render_template('admin/courses.html', courses=Course.query.order_by(Course.code).all())


def course_form(course):
    """one function for both 'new course' and 'edit course'"""
    if course:
        values = {'code': course.code, 'name': course.name, 'description': course.description or ''}
        active = course.status == 'Active'
    else:
        values, active = {}, True

    if request.method == 'POST':
        values = request.form
        active = 'active' in request.form
        code = request.form['code'].strip().upper()
        name = request.form['name'].strip()
        same_code = Course.query.filter_by(code=code).first()

        if not code or len(name) < 3:
            flash('Enter a course code and a name of at least 3 letters', 'danger')
        elif same_code and (course is None or same_code.id != course.id):
            flash('A course with this code already exists', 'danger')
        else:
            if course is None:
                course = Course()
            course.code = code
            course.name = name
            course.description = request.form.get('description', '').strip()
            course.status = 'Active' if active else 'Inactive'
            db.session.add(course)
            db.session.commit()
            flash('Course saved successfully', 'success')
            return redirect(url_for('admin.courses'))
    return render_template('admin/course_form.html', course=course, values=values, active=active)


@bp.route('/courses/new', methods=['GET', 'POST'])
@login_required('admin')
def course_new():
    return course_form(None)


@bp.route('/courses/<int:course_id>/edit', methods=['GET', 'POST'])
@login_required('admin')
def course_edit(course_id):
    return course_form(db.get_or_404(Course, course_id))


@bp.route('/courses/<int:course_id>/delete', methods=['POST'])
@login_required('admin')
def course_delete(course_id):
    course = db.get_or_404(Course, course_id)
    if course.exams:
        flash('This course has examinations. Make it inactive instead of deleting it', 'warning')
    else:
        db.session.delete(course)
        db.session.commit()
        flash('Course deleted successfully', 'success')
    return redirect(url_for('admin.courses'))


# ======================================================== examinations
@bp.route('/examinations')
@login_required('admin')
def exams():
    return render_template('admin/exams.html', exams=Examination.query.order_by(Examination.id.desc()).all())


def read_exam_form(f):
    """Checks the exam form. Returns (data, None) or (None, 'error text')."""
    course = db.session.get(Course, int(f['course_id'])) if f.get('course_id', '').isdigit() else None
    dates = {key: parse_date(f.get(key)) for key in DATE_FIELDS}
    try:
        duration = int(f['duration'])
        max_marks = float(f['max_marks'])
    except ValueError:
        duration, max_marks = 0, 0

    if course is None:
        return None, 'Choose a course'
    if len(f['name'].strip()) < 3:
        return None, 'Enter an exam name of at least 3 letters'
    if f['exam_type'] not in EXAM_TYPES or f['status'] not in EXAM_STATUSES:
        return None, 'Choose a type and a status'
    if duration < 1 or max_marks <= 0:
        return None, 'Duration and maximum marks must be above 0'
    if None in dates.values():
        return None, 'Fill in all four dates'
    if dates['slot_create_start'] > dates['slot_create_end'] or dates['book_start'] > dates['book_end']:
        return None, 'An end date cannot be before its start date'

    data = {'course_id': course.id, 'name': f['name'].strip(), 'exam_type': f['exam_type'],
            'duration': duration, 'max_marks': max_marks, 'status': f['status']}
    data.update(dates)
    return data, None


def exam_form(exam):
    """one function for both 'new exam' and 'edit exam'"""
    if exam:
        values = {'course_id': exam.course_id, 'name': exam.name, 'exam_type': exam.exam_type,
                  'duration': exam.duration, 'max_marks': '%g' % exam.max_marks, 'status': exam.status}
        for key in DATE_FIELDS:
            values[key] = getattr(exam, key).isoformat()
        selected = [u.id for u in exam.examiners]
        published = exam.result_published
    else:
        values, selected, published = {'status': 'Draft'}, [], False

    if request.method == 'POST':
        f = request.form
        values = f
        selected = [int(x) for x in f.getlist('examiner_ids') if x.isdigit()]
        published = 'result_published' in f
        data, error = read_exam_form(f)
        if error:
            flash(error, 'danger')
        else:
            if exam is None:
                exam = Examination()
            for key, value in data.items():
                setattr(exam, key, value)
            exam.result_published = published
            exam.examiners = User.query.filter(User.id.in_(selected), User.role == 'examiner').all()
            db.session.add(exam)
            db.session.commit()
            flash('Examination saved successfully', 'success')
            return redirect(url_for('admin.exams'))

    return render_template('admin/exam_form.html', exam=exam, values=values, selected=selected, published=published,
                           courses=Course.query.order_by(Course.code).all(), types=EXAM_TYPES, statuses=EXAM_STATUSES,
                           examiners=User.query.filter_by(role='examiner', status='active').order_by(User.name).all())


@bp.route('/examinations/new', methods=['GET', 'POST'])
@login_required('admin')
def exam_new():
    return exam_form(None)


@bp.route('/examinations/<int:exam_id>/edit', methods=['GET', 'POST'])
@login_required('admin')
def exam_edit(exam_id):
    return exam_form(db.get_or_404(Examination, exam_id))


@bp.route('/examinations/<int:exam_id>/delete', methods=['POST'])
@login_required('admin')
def exam_delete(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    if exam.bookings:
        flash('Students have booked this exam, so it cannot be deleted. Set its status to Closed', 'warning')
    else:
        Rubric.query.filter_by(examination_id=exam.id).delete()
        Slot.query.filter_by(examination_id=exam.id).delete()
        exam.examiners = []
        db.session.delete(exam)
        db.session.commit()
        flash('Examination deleted successfully', 'success')
    return redirect(url_for('admin.exams'))


# ======================================================== rubrics (marking criteria)
def exam_has_marks(exam):
    return Evaluation.query.join(Booking, Evaluation.booking_id == Booking.id) \
        .filter(Booking.examination_id == exam.id).first() is not None


def read_rubric_form(f, exam, rubric=None):
    """Returns (data, None) or (None, 'error text')."""
    try:
        max_marks = float(f['max_marks'])
        weightage = float(f.get('weightage') or 0)
    except ValueError:
        return None, 'Max marks and weightage must be numbers'
    if len(f['criterion'].strip()) < 2:
        return None, 'Enter a criteria name'
    if max_marks <= 0 or weightage < 0:
        return None, 'Max marks must be above 0 and weightage cannot be negative'
    others = sum(r.weightage for r in exam.rubrics if rubric is None or r.id != rubric.id)
    if others + weightage > 100:
        return None, 'The total weightage cannot be more than 100'
    return {'criterion': f['criterion'].strip(), 'max_marks': max_marks, 'weightage': weightage,
            'description': f.get('description', '').strip()}, None


@bp.route('/examinations/<int:exam_id>/rubrics', methods=['GET', 'POST'])
@login_required('admin')
def rubrics(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    locked = exam_has_marks(exam)
    if request.method == 'POST':
        data, error = read_rubric_form(request.form, exam)
        if locked:
            flash('Marks are already given for this exam, so the criteria are locked', 'warning')
        elif error:
            flash(error, 'danger')
        else:
            db.session.add(Rubric(examination_id=exam.id, **data))
            db.session.commit()
            flash('Criteria added successfully', 'success')
        return redirect(url_for('admin.rubrics', exam_id=exam.id))
    return render_template('admin/rubrics.html', exam=exam, rubrics=exam.rubrics, locked=locked,
                           total_weight=sum(r.weightage for r in exam.rubrics))


@bp.route('/rubrics/<int:rubric_id>/edit', methods=['GET', 'POST'])
@login_required('admin')
def rubric_edit(rubric_id):
    rubric = db.get_or_404(Rubric, rubric_id)
    if exam_has_marks(rubric.examination):
        flash('Marks are already given for this exam, so the criteria are locked', 'warning')
        return redirect(url_for('admin.rubrics', exam_id=rubric.examination_id))
    if request.method == 'POST':
        data, error = read_rubric_form(request.form, rubric.examination, rubric)
        if error:
            flash(error, 'danger')
        else:
            for key, value in data.items():
                setattr(rubric, key, value)
            db.session.commit()
            flash('Criteria updated successfully', 'success')
            return redirect(url_for('admin.rubrics', exam_id=rubric.examination_id))
    return render_template('admin/rubric_form.html', rubric=rubric)


@bp.route('/rubrics/<int:rubric_id>/delete', methods=['POST'])
@login_required('admin')
def rubric_delete(rubric_id):
    rubric = db.get_or_404(Rubric, rubric_id)
    if exam_has_marks(rubric.examination):
        flash('Marks are already given for this exam, so the criteria are locked', 'warning')
    else:
        db.session.delete(rubric)
        db.session.commit()
        flash('Criteria deleted successfully', 'success')
    return redirect(url_for('admin.rubrics', exam_id=rubric.examination_id))


# ======================================================== slots (admin can add / edit for any examiner)
@bp.route('/examinations/<int:exam_id>/slots')
@login_required('admin')
def slots(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    items = Slot.query.filter_by(examination_id=exam.id).order_by(Slot.slot_date, Slot.start_time).all()
    return render_template('admin/slots.html', exam=exam, slots=items)


def slot_form(exam, slot):
    """one function for both 'new slot' and 'edit slot'"""
    back = url_for('admin.slots', exam_id=exam.id)
    examiners = exam.examiners
    if slot:
        values = {'examiner_id': slot.examiner_id, 'slot_date': slot.slot_date.isoformat(),
                  'start_time': slot.start_time.strftime('%H:%M'), 'end_time': slot.end_time.strftime('%H:%M'),
                  'capacity': slot.capacity, 'status': slot.status}
    else:
        values = {}

    if request.method == 'POST':
        f = request.form
        values = f
        examiner = db.session.get(User, int(f['examiner_id'])) if f.get('examiner_id', '').isdigit() else None
        cancel = f.get('status') == 'Cancelled'

        if examiner is None or examiner not in exam.examiners:
            flash('Choose one of the examiners assigned to this exam', 'danger')
        else:
            data, error = check_slot(f, examiner.id, slot)
            if not error and slot and cancel and live_count(slot) > 0:
                error = 'Students have booked this slot, so it cannot be cancelled'
            if not error and slot and examiner.id != slot.examiner_id and live_count(slot) > 0:
                error = 'Students have booked this slot, so the examiner cannot be changed'
            if error:
                flash(error, 'danger')
            else:
                if slot is None:
                    slot = Slot(examination_id=exam.id)
                slot.examiner_id = examiner.id
                slot.slot_date, slot.start_time = data['slot_date'], data['start_time']
                slot.end_time, slot.capacity = data['end_time'], data['capacity']
                slot.status = 'Cancelled' if cancel else 'Available'
                slot.available = data['capacity']
                db.session.add(slot)
                db.session.flush()
                refresh_slot(slot)
                db.session.commit()
                flash('Slot saved successfully', 'success')
                return redirect(back)
    return render_template('slot_form.html', exam=exam, slot=slot, values=values, examiners=examiners,
                           is_admin=True, back=back)


@bp.route('/examinations/<int:exam_id>/slots/new', methods=['GET', 'POST'])
@login_required('admin')
def slot_new(exam_id):
    return slot_form(db.get_or_404(Examination, exam_id), None)


@bp.route('/slots/<int:slot_id>/edit', methods=['GET', 'POST'])
@login_required('admin')
def slot_edit(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    return slot_form(slot.examination, slot)


# ======================================================== examiners
@bp.route('/examiners')
@login_required('admin')
def examiners():
    return render_template('admin/examiners.html',examiners=User.query.filter_by(role='examiner').order_by(User.name).all())


@bp.route('/examiners/<int:user_id>', methods=['GET', 'POST'])
@login_required('admin')
def examiner_view(user_id):
    examiner = User.query.filter_by(id=user_id, role='examiner').first_or_404()
    if request.method == 'POST':
        status = request.form.get('status')
        if status in ('active', 'inactive'):
            examiner.status = status
            db.session.commit()
            flash('Examiner updated successfully', 'success')
            return redirect(url_for('admin.examiners'))
    return render_template('admin/examiner_view.html', examiner=examiner)


# ======================================================== students (all bookings)
@bp.route('/students')
@login_required('admin')
def students():
    exam_id = request.args.get('exam_id', '')
    q = request.args.get('q', '').strip()

    query = Booking.query.join(User, Booking.student_id == User.id)
    if exam_id.isdigit():
        query = query.filter(Booking.examination_id == int(exam_id))
    if q:
        query = query.filter(or_(User.name.like('%' + q + '%'), User.email.like('%' + q + '%')))
    return render_template('admin/students.html', bookings=query.order_by(Booking.id.desc()).all(),
                           exams=Examination.query.order_by(Examination.name).all(), exam_id=exam_id, q=q)
