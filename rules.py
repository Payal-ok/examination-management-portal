from datetime import date, datetime, timedelta
from database import db, Exam, Booking, Slot

# All the rules of the portal (who may do what, and when) live in this file.
# The route files only call these functions.

TYPES = ['Viva', 'Practical', 'Project Demo', 'Assessment']
STATUSES = ['Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed']
ADMIN_STATUSES = ['Draft', 'Slot Creation', 'Completed']   # the admin chooses these; the dates do the rest


def parse_date(text):
    """'2026-12-31' -> date, or None when it is not a valid date"""
    try:
        return datetime.strptime((text or '').strip(), '%Y-%m-%d').date()
    except ValueError:
        return None


def parse_time(text):
    """'14:30' -> time, or None"""
    try:
        return datetime.strptime((text or '').strip(), '%H:%M').time()
    except ValueError:
        return None


def open_for(exam, kind):
    """is slot creation ('slot') or booking ('book') open for this exam today?"""
    today = date.today()
    if kind == 'slot':
        return exam.status == 'Slot Creation' and exam.slot_start <= today <= exam.slot_end
    return exam.status == 'Booking Open' and exam.book_start <= today <= exam.book_end


def editable(slot):
    """an examiner can edit a slot until booking starts"""
    return slot.exam.status in ('Draft', 'Slot Creation')


def removable(slot):
    """an examiner can remove a slot only while slot creation is open (until the deadline)"""
    return open_for(slot.exam, 'slot')


def stage_by_date(exam):
    """the status a published exam must have today: before the booking period -> Slot Creation,
    during it -> Booking Open, after it -> Closed"""
    today = date.today()
    if today > exam.book_end:
        return 'Closed'
    return 'Booking Open' if today >= exam.book_start else 'Slot Creation'


def sync_exam_statuses():
    """moves every published exam to the status its dates ask for (Draft and Completed are left alone)"""
    changed = False
    for exam in Exam.query.filter(~Exam.status.in_(['Draft', 'Completed'])).all():
        stage = stage_by_date(exam)
        if exam.status != stage:
            exam.status = stage
            changed = True
    if changed:
        db.session.commit()


def next_change(exam):
    """(next status, date it happens) or None - shown to the admin"""
    if exam.status in ('Draft', 'Completed'):
        return None
    today = date.today()
    if today < exam.book_start:
        return ('Booking Open', exam.book_start)
    if today <= exam.book_end:
        return ('Closed', exam.book_end + timedelta(days=1))
    return None


def published(booking):
    """a student sees the result only after the admin sets the exam to Completed"""
    return booking.status == 'Completed' and booking.slot.exam.status == 'Completed'


# ---- each check returns an error message, or None when everything is fine
def check_slot(exam, day, start, end, capacity, slot=None):
    if day is None or start is None or end is None or capacity < 1 or end <= start:
        return 'Check the date, times and capacity.'
    if slot is None and not open_for(exam, 'slot'):
        return 'Slot creation is not open for this examination.'
    if slot is not None and not editable(slot):
        return 'Booking has started, this slot can no longer be changed.'


def check_booking(student, slot):
    if not open_for(slot.exam, 'book'):
        return 'Booking is not open for this examination.'
    if slot.status != 'Available' or slot.seats() <= 0:
        return 'This slot is full.'      # no overbooking
    duplicate = Booking.query.join(Slot).filter(Booking.student_id == student.id, Slot.exam_id == slot.exam_id,
                                                Booking.status.in_(['Booked', 'Completed'])).first()
    if duplicate:
        return 'You already have a booking for this examination.'


def check_cancel(student, booking):
    if booking.student_id != student.id or booking.status != 'Booked':
        return 'Cannot cancel this booking.'
    if not open_for(booking.slot.exam, 'book'):
        return 'The booking deadline has passed.'


def check_reschedule(booking, slot):
    if booking.status != 'Booked' or slot.exam_id != booking.slot.exam_id or slot.seats() <= 0 or slot.status == 'Cancelled':
        return 'Cannot reschedule to that slot.'


def can_evaluate(examiner, booking):
    """an examiner may evaluate only students booked into their own slots"""
    return booking is not None and booking.slot.examiner_id == examiner.id and booking.status != 'Cancelled'


def check_marks(rubrics, marks):
    if any(not 0 <= marks[r.id] <= r.max_marks for r in rubrics):
        return 'Marks must be between 0 and each criterion maximum.'
