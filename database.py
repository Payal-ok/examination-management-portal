

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime,date,time,timedelta
from werkzeug.security import generate_password_hash,check_password_hash
from sqlalchemy.exc import IntegrityError
db=SQLAlchemy()


exam_examiners = db.Table(
    'exam_examiners',
    db.Column('exam_id', db.Integer, db.ForeignKey('examination.id'), primary_key=True),
    db.Column('examiner_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
)

class User(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  name=db.Column(db.String(80),nullable=False)
  email=db.Column(db.String(120),unique=True,nullable=False)
  passhash=db.Column(db.String(256),nullable=False)
  role=db.Column(db.String(20),nullable=False)
  status=db.Column(db.String(20),nullable=False,default='active')
  phone=db.Column(db.String(20))
  department=db.Column(db.String(80))
  roll_no=db.Column(db.String(30),unique=True)

  slots=db.relationship('Slot',backref=db.backref('examiner',lazy=True))
  bookings=db.relationship('Booking',backref=db.backref('student',lazy=True))


  @property
  def password(self):
    raise AttributeError('Password is not a readable attribute')

  @password.setter
  def password(self,password):
    self.passhash=generate_password_hash(password)

  def check_password(self,password):
    return check_password_hash(self.passhash,password)



class Course(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  code=db.Column(db.String(20),unique=True,nullable=False)
  name=db.Column(db.String(100),nullable=False)
  description=db.Column(db.String(256))
  status=db.Column(db.String(20),nullable=False,default='Active')

  exams=db.relationship('Examination',backref=db.backref('course',lazy=True))



class Examination(db.Model):
  id = db.Column(db.Integer,primary_key=True)
  course_id=db.Column(db.Integer,db.ForeignKey('course.id'),nullable=False)
  name=db.Column(db.String(100),nullable=False)
  exam_type=db.Column(db.String(30),nullable=False)
  duration=db.Column(db.Integer,nullable=False)
  max_marks=db.Column(db.Float,nullable=False)
  slot_create_start=db.Column(db.Date,nullable=False)
  slot_create_end=db.Column(db.Date,nullable=False)
  book_start=db.Column(db.Date,nullable=False)
  book_end=db.Column(db.Date,nullable=False)
  status=db.Column(db.String(20),nullable=False,default='Draft')
  result_published=db.Column(db.Boolean,nullable=False,default=False)


  rubrics=db.relationship('Rubric',backref=db.backref('examination'),lazy=True)
  slots=db.relationship('Slot',backref=db.backref('examination'),lazy=True)
  examiners=db.relationship('User',secondary=exam_examiners,backref=db.backref('assigned_exams',lazy=True))
  bookings=db.relationship('Booking',backref=db.backref('examination'),lazy=True)

class Rubric(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  examination_id=db.Column(db.Integer,db.ForeignKey('examination.id'),nullable=False)
  criterion=db.Column(db.String(100),nullable=False)
  max_marks=db.Column(db.Float,nullable=False)
  weightage=db.Column(db.Float,nullable=False,default=0)
  description=db.Column(db.String(256))


class Slot(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  examination_id=db.Column(db.Integer,db.ForeignKey('examination.id'),nullable=False)
  examiner_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False)
  slot_date=db.Column(db.Date,nullable=False)
  start_time=db.Column(db.Time,nullable=False)
  end_time=db.Column(db.Time,nullable=False)
  capacity=db.Column(db.Integer,nullable=False)
  available=db.Column(db.Integer,nullable=False)
  status=db.Column(db.String(20),nullable=False,default='Available')

  bookings=db.relationship('Booking',backref=db.backref('slot',lazy=True))

class Booking(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  student_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False)
  slot_id=db.Column(db.Integer,db.ForeignKey('slot.id'),nullable=False)
  examination_id=db.Column(db.Integer,db.ForeignKey('examination.id'),nullable=False)
  booking_date=db.Column(db.DateTime,nullable=False,default=datetime.now)
  status=db.Column(db.String(20),nullable=False,default='Booked')

  evaluation=db.relationship('Evaluation',backref=db.backref('booking',lazy=True),uselist=False)

  __table_args__=(db.Index('uq_live_booking','student_id','examination_id',unique=True,sqlite_where=db.text("status In('Booked','Completed')")),)

class Evaluation(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  booking_id=db.Column(db.Integer,db.ForeignKey('booking.id'),nullable=False)
  examiner_id=db.Column(db.Integer,db.ForeignKey('user.id'),nullable=False)
  total_marks=db.Column(db.Float,nullable=False)
  remarks=db.Column(db.String(500))
  evaluated_at=db.Column(db.DateTime,nullable=False,default=datetime.now)

  scores=db.relationship('EvaluationScore',backref=db.backref('evaluation',lazy=True))

class EvaluationScore(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  evaluation_id=db.Column(db.Integer,db.ForeignKey('evaluation.id'),nullable=False)
  rubric_id=db.Column(db.Integer,db.ForeignKey('rubric.id'),nullable=False)
  marks=db.Column(db.Float,nullable=False)

  rubric=db.relationship('Rubric')




#======rules=====
LIVE = ['Booked', 'Completed']     

def parse_date(text):
    
    try:
        return datetime.strptime((text or '').strip(), '%Y-%m-%d').date()
    except ValueError:
        return None


def parse_time(text):
    
    for pattern in ('%H:%M', '%H:%M:%S'):
        try:
            return datetime.strptime((text or '').strip(), pattern).time()
        except ValueError:
            pass
    return None


def slot_creation_open(exam):
    return exam.status == 'Slot Creation' and exam.slot_create_start <= date.today() <= exam.slot_create_end


def booking_open(exam):
    return exam.status == 'Booking Open' and exam.book_start <= date.today() <= exam.book_end


def live_count(slot):
    
    return Booking.query.filter(Booking.slot_id == slot.id, Booking.status.in_(LIVE)).count()


def refresh_slot(slot):
    
    if slot.status == 'Cancelled':
        return
    slot.available = max(slot.capacity - live_count(slot), 0)
    slot.status = 'Full' if slot.available == 0 else 'Available'


def examiner_busy(examiner_id, slot_date, start, end, ignore_slot_id=None):
    
    others = Slot.query.filter(Slot.examiner_id == examiner_id, Slot.slot_date == slot_date,
                               Slot.status != 'Cancelled').all()
    for other in others:
        if other.id != ignore_slot_id and start < other.end_time and other.start_time < end:
            return True
    return False


def check_slot(form, examiner_id, slot=None):
   
    slot_date = parse_date(form.get('slot_date'))
    start = parse_time(form.get('start_time'))
    end = parse_time(form.get('end_time'))
    try:
        capacity = int(form.get('capacity', ''))
    except ValueError:
        capacity = 0

    if slot_date is None or start is None or end is None:
        return None, 'Enter a valid date, start time and end time'
    if slot_date < date.today():
        return None, 'The slot date cannot be in the past'
    if end <= start:
        return None, 'End time must be after the start time'
    if capacity < 1:
        return None, 'Capacity must be at least 1'
    if slot is not None and capacity < live_count(slot):
        return None, 'Capacity cannot be less than the students already booked'
    if examiner_busy(examiner_id, slot_date, start, end, ignore_slot_id=slot.id if slot else None):
        return None, 'This examiner already has a slot at an overlapping time'
    return {'slot_date': slot_date, 'start_time': start, 'end_time': end, 'capacity': capacity}, None


def book_slot(student, slot):
    
    exam = slot.examination
    if not booking_open(exam):
        return False, 'Booking is not open for this examination'
    if slot.status != 'Available' or slot.available <= 0:
        return False, 'Sorry, this slot is full'
    if slot.slot_date < date.today():
        return False, 'This slot has already passed'

    mine = Booking.query.filter(Booking.student_id == student.id, Booking.status.in_(LIVE)).all()
    for b in mine:
        if b.examination_id == exam.id:
            return False, 'You already have a booking for this examination'
        if (b.slot.slot_date == slot.slot_date and
                slot.start_time < b.slot.end_time and b.slot.start_time < slot.end_time):
            return False, 'This slot overlaps with another booking of yours'

    try:
        db.session.add(Booking(student_id=student.id, slot_id=slot.id, examination_id=exam.id))
        db.session.flush()
        if live_count(slot) > slot.capacity:        # someone else took the last seat a moment ago
            db.session.rollback()
            return False, 'Sorry, this slot is full'
        refresh_slot(slot)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return False, 'You already have a booking for this examination'
    return True, 'Slot booked successfully'


def cancel_booking(booking):
    
    if booking.status != 'Booked':
        return False, 'Only a booked exam can be cancelled'
    if booking.slot.slot_date <= date.today():
        return False, 'It is too late to cancel this booking'
    booking.status = 'Cancelled'
    db.session.flush()
    refresh_slot(booking.slot)
    db.session.commit()
    return True, 'Booking cancelled successfully'