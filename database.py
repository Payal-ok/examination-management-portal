from datetime import date
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash

db = SQLAlchemy()


class User(db.Model):  # admin, examiner and student share this table
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    phone = db.Column(db.String(20))
    department = db.Column(db.String(80))
    status = db.Column(db.String(20), default='active')  # examiner: pending/approved/rejected/deactivated


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(300))
    status = db.Column(db.String(20), default='Active')
    exams = db.relationship('Exam', backref='course')


class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    etype = db.Column(db.String(30))
    duration = db.Column(db.Integer)
    max_marks = db.Column(db.Float, default=0, nullable=False)
    slot_start = db.Column(db.Date)
    slot_end = db.Column(db.Date)
    book_start = db.Column(db.Date)
    book_end = db.Column(db.Date)
    status = db.Column(db.String(20), default='Draft')
    rubrics = db.relationship('Rubric', backref='exam', cascade='all, delete-orphan')
    slots = db.relationship('Slot', backref='exam')


class Rubric(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False)
    criterion = db.Column(db.String(100), nullable=False)
    max_marks = db.Column(db.Float, default=0, nullable=False)
    weightage = db.Column(db.Float, default=0)
    description = db.Column(db.String(300))


class Slot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date)
    start_time = db.Column(db.Time)
    end_time = db.Column(db.Time)
    capacity = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='Available')  # Available/Full/Cancelled/Completed
    examiner = db.relationship('User')
    bookings = db.relationship('Booking', backref='slot')

    def seats(self):
        taken = len([b for b in self.bookings if b.status in ('Booked', 'Completed')])
        return self.capacity - taken

    def refresh(self):  # closes the slot when full, reopens when a seat frees up
        if self.status in ('Available', 'Full'):
            self.status = 'Full' if self.seats() <= 0 else 'Available'


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('slot.id'), nullable=False)
    booking_date = db.Column(db.Date, default=date.today)
    status = db.Column(db.String(20), default='Booked')  # Booked/Cancelled/Completed
    remarks = db.Column(db.Text)
    total = db.Column(db.Float)
    student = db.relationship('User')
    scores = db.relationship('Score', backref='booking', cascade='all, delete-orphan')


class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey('rubric.id'), nullable=False)
    marks = db.Column(db.Float, default=0)
    rubric = db.relationship('Rubric')


def create_admin():
    if not User.query.filter_by(role='admin').first():
        db.session.add(User(name='Admin', email='admin@emp.com', role='admin',
                            password=generate_password_hash('admin123')))
        db.session.commit()
