from sqlalchemy.exc import IntegrityError
from database import db,Booking, Slot,Rubric,Evaluation,EvaluationScore
from helpers import today,parse_date,parse_time
LIVE=['Booked','Completed']

def slot_creation_open(exam):
  return exam.status=='Slot Creation' and exam.slot_create_start<=today()<=exam.slot_create_end


def booking_open(exam):
  return exam.status=='Booking open' and exam.book_start<=today()<=exam.book_end

def slot_editable(exam):
  return exam.status in ('Draft','Slot Creation') and todat()<exam.book_start


#----------slots

def live_count(slot):
  return Booking.query.filter(Booking.slot_id==slot.id,Booking.status.in_(LIVE)).count()

def refresh_slot(slot):
  if slot.status=='Cancelled':
    return
  booked=Booking.query.filter_by(slot_id=slot.id,status='Booked').count()
  done=Booking.query.filter_by(slot_id=slot.id,status='Completed').count()
  slot.available=max(slot.capacity-booked-done,0)
  if booked==0 and done>0:
    slot.status=='Completed'
  elif slot.available==0:
    slot.status="Full"
  else:
    slot.status='Available'

def examiner_has_clash(examiner_id,slot_date,start,end,ignore_slot_id=None):
    others=Slot.query.filter(Slot.examiner_id==examiner_id,Slot.slot_date==slot_date,Slot.status!='Cancelled').all()
    for other in others:
      if other.id!=ignore_slot_id and start<other.end_time and other.start_time <end:
           return True 
    return False
def check_slot_form(form,examiner_id,slot=None):
    slot_date=parse_date(form.get('slot_date'))
    start=parse_time(form.get('start_time'))
    end=parse_date(form.get('end_time'))
    try:
       capacity=int(form.get('capacity',''))
    except ValueError:
       capacity=0
    if slot_date is None or start is None or end is None:
       return None,'Enter a valid date,start time and end time '
    if slot_date<today():
       return None,'The slot date cannot be in the past'
    if start>=end:
       return None,'End time mustbe after the start time'
    if capacity<1:
       return None,'Maximum students must be at least 1'
    if slot is not None and capacity < live_count(slot):
       return None,'This examiner already has a slot at an overlapping time'
       return {'slot_date':slot_date,'start_time':start,'end_time':end,'capacity':capacity},None


def student_has_clash(student_id,slot,ignore_booking_id=None):
   mine=Booking.query.join(Slot,Booking.slot_id==Slot.id).filter(Booking.student_id==student_id,Booking.status=='Booked',Slot.slot_date==slot.slot_date).all()
   for b in mine:
      if b.id!=ignore_booking_id and slot.start_time<b.slot.end_time and b.slot.start_time < slot.end_time:
         return True
      return False


def book_slot(student,slot):
    exam=slot.examination
    if not booking_open(exam):
      return False,'Booking is not open for this examination'
    if slot.status!='Available' or slot.available<=0:
       return False,'Sorry,this slot is full'
    if slot.slot_date<today():
       return False,'This slot has already passed'
    already=Booking.query.filter(Booking.student_id==student.id,Booking.examination_id==exam.id,Booking.status.in_(LIVE)).first()


    if already:
       return False,'You already have a booking for this examination'
    if student_has_clash(student.id,slot):
       return False,'This slot overlaps with another booking of yours'
    try:
        db.session.add(Booking(student_id=student.id,slot_id=slot.id,examination_id=exam.id))
        db.session.flush()
        if live_count(slot)>slot.capacity:
          db.session.rollback()
          return False,'Sorry this slot is full'
        refresh_slot(slot)
        db.session.commit()
      
    except IntegrityError:
       db.session.rollback()
       return False,'You already have a  booking for this examination'
    return True,'slot booked successfully'
def cancel_booking(booking):
    if booking.status!='Booked':
      return False,'Only active bookings can be cancelled'
    if today() > booking.examination.book_end:
       return False,'The booking deadline has passed,so this booking cannot be cancelled'
    booking.status='Cancelled'
    db.session.flush()
    refresh_slot(booking.slot)
    db.session.commit()
    return True,'Booking cancelled'

def move_booking(booking, new_slot):
    
    if booking.status != 'Booked':
        return False, 'Only active bookings can be rescheduled'
    if new_slot.examination_id != booking.examination_id:
        return False, 'Choose a slot of the same examination'
    if new_slot.id == booking.slot_id:
        return False, 'The booking is already in this slot'
    if new_slot.status != 'Available' or new_slot.available <= 0:
        return False, 'That slot has no free seats'
    if new_slot.slot_date < today():
        return False, 'That slot is in the past'
    if student_has_clash(booking.student_id, new_slot, ignore_booking_id=booking.id):
        return False, 'That slot overlaps with another booking of this student'
    old_slot = booking.slot
    booking.slot_id = new_slot.id
    db.session.flush()
    db.session.refresh(booking)
    refresh_slot(old_slot)
    refresh_slot(new_slot)
    db.session.commit()
    return True, 'Booking rescheduled'


def compute_total(rubrics, scores, max_marks):
    """Each criterion counts (marks / criterion max) x weightage. Scaled to the exam's max marks."""
    weight_sum = sum(r.weightage for r in rubrics)
    if weight_sum > 0:
        part = sum((scores[r.id] / r.max_marks) * r.weightage for r in rubrics) / weight_sum
        return round(part * max_marks, 2)
    return round(sum(scores.values()), 2)



def save_evaluation(examiner, booking, form):
    slot = booking.slot
    exam = booking.examination
    if slot.examiner_id != examiner.id:
        return False, 'You can evaluate only students booked into your own slots'
    if booking.status == 'Cancelled':
        return False, 'This booking was cancelled'
    if slot.slot_date > today():
        return False, 'Evaluation opens on the day of the examination'
    if exam.result_published:
        return False, 'Results are published, so the marks are locked'
    rubrics = Rubric.query.filter_by(examination_id=exam.id).order_by(Rubric.id).all()
    if not rubrics:
        return False, 'The Admin has not added rubric criteria for this examination yet'

    scores = {}
    for r in rubrics:
        try:
            value = float(form.get('marks_' + str(r.id), ''))
        except ValueError:
            return False, 'Enter marks for ' + r.criterion
        if value < 0 or value > r.max_marks:
            return False, 'Marks for ' + r.criterion + ' must be between 0 and ' + str(r.max_marks)
        scores[r.id] = value

    total = compute_total(rubrics, scores, exam.max_marks)
    remarks = form.get('remarks', '').strip()
    evaluation = booking.evaluation
    if evaluation is None:
        evaluation = Evaluation(booking_id=booking.id, examiner_id=examiner.id, total_marks=total, remarks=remarks)
        db.session.add(evaluation)
        db.session.flush()
    else:
        evaluation.total_marks = total
        evaluation.remarks = remarks
        EvaluationScore.query.filter_by(evaluation_id=evaluation.id).delete()
    for r in rubrics:
        db.session.add(EvaluationScore(evaluation_id=evaluation.id, rubric_id=r.id, marks=scores[r.id]))
    booking.status = 'Completed'
    db.session.flush()
    refresh_slot(slot)
    db.session.commit()
    return True, 'Marks saved: ' + ('%g' % total) + ' / ' + ('%g' % exam.max_marks)

    
   
