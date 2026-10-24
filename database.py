from app import app

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash,check_password_hash

db=SQLAlchemy(app)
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

with app.app_context():
  db.create_all()
  first_admin=User.query.filter_by(role='admin').first()
  if not first_admin:
    admin=User(name="Admin",email="admin@example.com",password="Admin@123",role="admin")
    db.session.add(admin)
    db.session.commit()