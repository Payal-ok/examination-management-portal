from flask import Blueprint, render_template, request, redirect, url_for, flash
from sqlalchemy import or_
from werkzeug.security import generate_password_hash
from database import db, User, Course, Exam, Rubric, Slot, Booking, Score
from rules import parse_date, check_reschedule, next_change
from routes.routes import role_required, f

bp = Blueprint('admin', __name__, url_prefix='/admin')


# ========== dashboard ==============
@bp.route('/')
@role_required('admin')
def dashboard(me):
    counts = {'Courses': Course.query.count(), 'Examinations': Exam.query.count(),
              'Examiners': User.query.filter_by(role='examiner').count(),
              'Students': User.query.filter_by(role='student').count(),
              'Slots': Slot.query.count(), 'Bookings': Booking.query.count()}
    pending = User.query.filter_by(role='examiner', status='pending').all()
    phases = [(e, next_change(e)) for e in Exam.query.all()]
    return render_template('admin/dashboard.html', counts=counts, pending=pending, phases=phases)


# ==========courses ===========
@bp.route('/courses', defaults={'cid': None}, methods=['GET', 'POST'])
@bp.route('/courses/<int:cid>', methods=['GET', 'POST'])
@role_required('admin')
def courses(me, cid):
    c = db.session.get(Course, cid) if cid else None
    if request.method == 'POST':
        c = c or Course()
        c.name, c.description, c.status = f('name'), f('description'), f('status')
        db.session.add(c)
        db.session.commit()
        return redirect(url_for('admin.courses'))
    return render_template('admin/courses.html', items=Course.query.all(), c=c)


@bp.route('/courses/<int:cid>/delete', methods=['POST'])
@role_required('admin')
def del_course(me, cid):
    c = db.get_or_404(Course, cid)
    if c.exams:
        flash('Remove its examinations first.', 'danger')
    else:
        db.session.delete(c)
        db.session.commit()
    return redirect(url_for('admin.courses'))


# =============== examinations and rubrics ==============
@bp.route('/exams', defaults={'eid': None}, methods=['GET', 'POST'])
@bp.route('/exams/<int:eid>', methods=['GET', 'POST'])
@role_required('admin')
def exams(me, eid):
    e = db.session.get(Exam, eid) if eid else None
    if request.method == 'POST':
        dates = [parse_date(f(k)) for k in ('slot_start', 'slot_end', 'book_start', 'book_end')]
        if not f('course_id').isdigit():
            flash('Create an active course first.', 'danger')
        elif None in dates or dates[0] > dates[1] or dates[2] > dates[3]:
            flash('Please enter valid dates (start before end).', 'danger')
        elif not f('duration').isdigit() or not f('max_marks').replace('.', '', 1).isdigit():
            flash('Duration and maximum marks must be numbers.', 'danger')
        else:
            e = e or Exam()
            e.course_id, e.name, e.etype = int(f('course_id')), f('name'), f('etype')
            e.duration = int(f('duration')) 
            e.max_marks=float(f('max_marks'))
            e.slot_start, e.slot_end, e.book_start, e.book_end = dates
            e.status = f('status')
            db.session.add(e)
            db.session.commit()
            return redirect(url_for('admin.exams'))
    return render_template('admin/exams.html', items=Exam.query.all(), e=e, courses=Course.query.filter_by(status='Active').all())


@bp.route('/exams/<int:eid>/status', methods=['POST'])
@role_required('admin')
def exam_status(me, eid):  
    db.get_or_404(Exam, eid).status = f('status')
    db.session.commit()
    return redirect(url_for('admin.exams'))


@bp.route('/exams/<int:eid>/delete', methods=['POST'])
@role_required('admin')
def del_exam(me, eid):
    e = db.get_or_404(Exam, eid)
    if e.slots:
        flash('This examination already has slots.', 'danger')
    else:
        db.session.delete(e)
        db.session.commit()
    return redirect(url_for('admin.exams'))


@bp.route('/exams/<int:eid>/rubrics', methods=['GET', 'POST'])
@role_required('admin')
def rubrics(me, eid):
    e = db.get_or_404(Exam, eid)
    if request.method == 'POST':
        if not f('max_marks').replace('.', '', 1).isdigit():
            flash('Maximum marks must be a number.', 'danger')
        else:
            db.session.add(Rubric(exam_id=eid, criterion=f('criterion'), max_marks=float(f('max_marks')),
                                  weightage=float(f('weightage') or 0), description=f('description')))
            db.session.commit()
    return render_template('admin/rubrics.html', e=e)


@bp.route('/rubrics/<int:rid>/delete', methods=['POST'])
@role_required('admin')
def del_rubric(me, rid):
    r = db.get_or_404(Rubric, rid)
    eid = r.exam_id
    Score.query.filter_by(rubric_id=rid).delete()
    db.session.delete(r)
    db.session.commit()
    return redirect(url_for('admin.rubrics', eid=eid))


# ============== examiners and students ============
def people_page(kind):
    q = request.args.get('q', '').strip()
    users = User.query.filter_by(role=kind[:-1])
    if q:
        users = users.filter(or_(User.name.ilike('%' + q + '%'), User.id == (int(q) if q.isdigit() else -1)))
    return render_template('admin/people.html', items=users.all(), kind=kind, q=q)


@bp.route('/examiners', methods=['GET', 'POST'])
@role_required('admin')
def examiners(me):
    if request.method == 'POST':  
        if User.query.filter_by(email=f('email')).first():
            flash('Email already registered.', 'danger')
        else:
            db.session.add(User(name=f('name'), email=f('email'), password=generate_password_hash(f('password')),
                                role='examiner', phone=f('phone'), department=f('department'), status='approved'))
            db.session.commit()
    return people_page('examiners')


@bp.route('/students')
@role_required('admin')
def students(me):
    return people_page('students')


@bp.route('/examiners/<int:uid>/<action>', methods=['POST'])
@role_required('admin')
def examiner_action(me, uid, action):
    u = db.get_or_404(User, uid)
    new_status = {'APPROVE': 'approved', 'REJECT': 'rejected', 'DEACTIVATE': 'deactivated'}.get(action)
    if action == 'REJECT' and u.status == 'approved':
        new_status = 'pending'   
    if u.role == 'examiner' and new_status:
        u.status = new_status
        db.session.commit()
    return redirect(request.referrer or url_for('admin.examiners'))


#=========== slots and bookings ============
@bp.route('/slots')
@role_required('admin')
def slots(me):
    return render_template('admin/slots.html', items=Slot.query.order_by(Slot.date).all(),
                           examiners=User.query.filter_by(role='examiner', status='approved').all())


@bp.route('/slots/<int:sid>/examiner', methods=['POST'])
@role_required('admin')
def change_examiner(me, sid):
    if not f('examiner_id').isdigit():
        flash('Please select an approved examiner.', 'danger')
        return redirect(url_for('admin.slots'))
    db.get_or_404(Slot, sid).examiner_id = int(f('examiner_id'))
    db.session.commit()
    return redirect(url_for('admin.slots'))


@bp.route('/bookings')
@role_required('admin')
def bookings(me):
    return render_template('admin/bookings.html', items=Booking.query.order_by(Booking.id.desc()).all())


@bp.route('/bookings/<int:bid>/reschedule', methods=['POST'])
@role_required('admin')
def reschedule(me, bid):
    b = db.get_or_404(Booking, bid)
    if not f('slot_id').isdigit():
        flash('Please select a slot.', 'danger')
        return redirect(url_for('admin.bookings'))
    new = db.get_or_404(Slot, int(f('slot_id')))
    old = b.slot
    error = check_reschedule(b, new)
    if error:
        flash(error, 'danger')
    else:
        b.slot = new
        db.session.commit()
        old.refresh()
        new.refresh()
        db.session.commit()
    return redirect(url_for('admin.bookings'))


@bp.route('/search')
@role_required('admin')
def search(me):
    q = request.args.get('q', '').strip()
    like, n = '%' + q + '%', (int(q) if q.isdigit() else -1)
    people = User.query.filter(User.role != 'admin', or_(User.name.ilike(like), User.id == n)).all()
    crs = Course.query.filter(or_(Course.name.ilike(like), Course.id == n)).all()
    exs = Exam.query.filter(or_(Exam.name.ilike(like), Exam.id == n)).all()
    bks = Booking.query.join(User, Booking.student_id == User.id).filter(or_(User.name.ilike(like), Booking.id == n)).all()
    return render_template('admin/search.html', q=q, people=people, crs=crs, exs=exs, bks=bks)