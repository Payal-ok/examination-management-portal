from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import db, Exam, Slot, Booking
from rules import open_for, published, check_booking, check_cancel
from routes.routes import role_required

bp = Blueprint('student', __name__, url_prefix='/student')


@bp.route('/')
@role_required('student')
def dashboard(me):
    mine = Booking.query.filter_by(student_id=me.id).all()
    open_exams = [e for e in Exam.query.all() if open_for(e, 'book')]
    free_slots = [s for e in open_exams for s in e.slots if s.status == 'Available']
    return render_template('student/dashboard.html', exams=open_exams, slots=free_slots,
                           upcoming=[b for b in mine if b.status == 'Booked'], results=[b for b in mine if published(b)])


@bp.route('/exams')
@role_required('student')
def exams(me):
    q, t = request.args.get('q', '').strip(), request.args.get('etype', '')
    found = Exam.query.filter(Exam.status != 'Draft')
    if q:
        found = found.filter(Exam.name.ilike('%' + q + '%'))
    if t:
        found = found.filter_by(etype=t)
    return render_template('student/exams.html', items=found.all(), q=q, t=t)


@bp.route('/book/<int:sid>', methods=['POST'])
@role_required('student')
def book(me, sid):
    s = db.get_or_404(Slot, sid)
    error = check_booking(me, s)
    if error:
        flash(error, 'danger')
    else:
        db.session.add(Booking(student_id=me.id, slot_id=s.id))
        db.session.commit()
        s.refresh()          # the slot closes when it is full
        db.session.commit()
        flash('Slot booked.', 'success')
    return redirect(request.referrer or url_for('student.dashboard'))


@bp.route('/cancel/<int:bid>', methods=['POST'])
@role_required('student')
def cancel(me, bid):
    b = db.get_or_404(Booking, bid)
    error = check_cancel(me, b)
    if error:
        flash(error, 'danger')
    else:
        b.status = 'Cancelled'
        db.session.commit()
        b.slot.refresh()
        db.session.commit()
    return redirect(url_for('student.history'))


@bp.route('/history')
@role_required('student')
def history(me):
    return render_template('student/history.html', items=Booking.query.filter_by(student_id=me.id).order_by(Booking.id.desc()).all())
