from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from sqlalchemy import or_
from database import (db, Course, Examination, Slot, Booking, LIVE, booking_open, book_slot, cancel_booking)
from routes import login_required, get_current_user
from datetime import date

bp = Blueprint('student', __name__, url_prefix='/student')


def available_slots(student):
    """slots this student can book now: exam is open for booking, seats are free, exam not booked already"""
    taken = [b.examination_id for b in
             Booking.query.filter(Booking.student_id == student.id, Booking.status.in_(LIVE)).all()]
    slots = Slot.query.filter(Slot.status == 'Available', Slot.available > 0, Slot.slot_date >= date.today()) \
        .order_by(Slot.slot_date, Slot.start_time).all()
    return [s for s in slots if booking_open(s.examination) and s.examination_id not in taken]


def my_booking_or_403(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    if booking.student_id != get_current_user().id:
        abort(403)
    return booking


# ======================================================== home = open slots + my upcoming exams
@bp.route('/')
@login_required('student')
def dashboard():
    user = get_current_user()
    upcoming = Booking.query.join(Slot, Booking.slot_id == Slot.id) \
        .filter(Booking.student_id == user.id, Booking.status == 'Booked', Slot.slot_date >= date.today()) \
        .order_by(Slot.slot_date, Slot.start_time).all()
    return render_template('student/dashboard.html', slots=available_slots(user), upcoming=upcoming)


# ======================================================== exams
@bp.route('/exams')
@login_required('student')
def exams():
    q = request.args.get('q', '').strip()
    query = Examination.query.join(Course, Examination.course_id == Course.id) \
        .filter(Examination.status != 'Draft')
    if q:
        like = '%' + q + '%'
        query = query.filter(or_(Examination.name.like(like), Course.name.like(like), Course.code.like(like)))
    return render_template('student/exams.html', exams=query.order_by(Examination.id).all(), q=q)


@bp.route('/exams/<int:exam_id>')
@login_required('student')
def exam_detail(exam_id):
    user = get_current_user()
    exam = db.get_or_404(Examination, exam_id)
    if exam.status == 'Draft':
        abort(404)
    slots = Slot.query.filter(Slot.examination_id == exam.id, Slot.status != 'Cancelled') \
        .order_by(Slot.slot_date, Slot.start_time).all()
    mine = Booking.query.filter(Booking.student_id == user.id, Booking.examination_id == exam.id,
                                Booking.status.in_(LIVE)).first()
    return render_template('student/exam_detail.html', exam=exam, slots=slots, mine=mine)


# ======================================================== book / cancel (both ask "are you sure?" first)
@bp.route('/book/<int:slot_id>', methods=['GET', 'POST'])
@login_required('student')
def book(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    if request.method == 'POST':
        ok, message = book_slot(get_current_user(), slot)
        flash(message, 'success' if ok else 'danger')
        return redirect(url_for('student.dashboard'))
    message = 'Book "%s" on %s at %s?' % (slot.examination.name, slot.slot_date, slot.start_time.strftime('%H:%M'))
    return render_template('confirm.html', title='Confirm booking', message=message, yes='Yes, book it',
                           back=url_for('student.dashboard'))


@bp.route('/cancel/<int:booking_id>', methods=['GET', 'POST'])
@login_required('student')
def cancel(booking_id):
    booking = my_booking_or_403(booking_id)
    if request.method == 'POST':
        ok, message = cancel_booking(booking)
        flash(message, 'success' if ok else 'danger')
        return redirect(url_for('student.dashboard'))
    message = 'Cancel your booking for "%s" on %s?' % (booking.examination.name, booking.slot.slot_date)
    return render_template('confirm.html', title='Cancel booking', message=message, yes='Yes, cancel it',
                           back=url_for('student.dashboard'))


# ======================================================== history + score
@bp.route('/history')
@login_required('student')
def history():
    bookings = Booking.query.filter_by(student_id=get_current_user().id).order_by(Booking.id.desc()).all()
    return render_template('student/history.html', bookings=bookings)


@bp.route('/result/<int:booking_id>')
@login_required('student')
def result(booking_id):
    booking = my_booking_or_403(booking_id)
    if booking.evaluation is None or not booking.examination.result_published:
        flash('The result is not published yet', 'warning')
        return redirect(url_for('student.history'))
    return render_template('student/result.html', booking=booking, evaluation=booking.evaluation)
