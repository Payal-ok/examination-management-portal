from datetime import date
from functools import wraps
from flask import Blueprint, render_template, request, flash, redirect, url_for, session, abort, jsonify
from sqlalchemy import or_
from database import (db, User, Course, Examination, Slot, Booking,
                      live_count, booking_open, slot_creation_open)

bp = Blueprint('routes', __name__)



def get_current_user():
    user_id = session.get('user_id')
    if user_id is None:
        return None
    return db.session.get(User, user_id)


def login_required(role=None):
    """@login_required('admin') = only admin.   @login_required() = any logged in user."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if user is None:
                flash('Please log in first', 'warning')
                return redirect(url_for('routes.login'))
            if role and user.role != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def home_for(user):
    
    if user.role == 'admin':
        return url_for('admin.dashboard')
    if user.role == 'examiner':
        return url_for('examiner.dashboard')
    return url_for('student.dashboard')


@bp.app_context_processor
def inject():
    
    return {'current_user': get_current_user(), 'today': date.today(), 'live_count': live_count,
            'booking_open': booking_open, 'slot_creation_open': slot_creation_open}


@bp.app_errorhandler(403)
def forbidden(error):
    return render_template('error.html', message='You do not have access to this page'), 403


@bp.app_errorhandler(404)
def not_found(error):
    return render_template('error.html', message='Page not found'), 404


# ======================================================== login / register
@bp.route('/')
def index():
    user = get_current_user()
    if user:
        return redirect(home_for(user))
    return render_template('index.html')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(request.form['password']):
            flash('Incorrect email or password', 'danger')
        elif user.status == 'pending':
            flash('Your account is waiting for admin approval', 'warning')
        elif user.status == 'inactive':
            flash('Your account is deactivated', 'danger')
        else:
            session['user_id'] = user.id
            flash('Logged in successfully', 'success')
            return redirect(home_for(user))
        return redirect(url_for('routes.login'))
    return render_template('login.html')


@bp.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Logged out', 'info')
    return redirect(url_for('routes.login'))


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        role = request.form['role']
        department = request.form.get('department', '').strip()

        error = None
        if len(name) < 2 or '@' not in email:
            error = 'Enter your name and a valid email'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters'
        elif password != request.form['confirm_password']:
            error = 'Passwords do not match'
        elif role not in ('student', 'examiner'):
            error = 'Choose student or examiner'
        elif role == 'examiner' and not department:
            error = 'Examiners must enter a department'
        elif User.query.filter_by(email=email).first():
            error = 'This email is already registered'
        if error:
            flash(error, 'danger')
            return redirect(url_for('routes.register'))

        # examiners must be approved by the admin before they can log in
        status = 'pending' if role == 'examiner' else 'active'
        db.session.add(User(name=name, email=email, password=password, role=role,
                            phone=request.form.get('phone', '').strip(), department=department, status=status))
        db.session.commit()
        flash('Registered successfully. Please log in', 'success')
        return redirect(url_for('routes.login'))
    return render_template('register.html')


# ======================================================== profile + search
@bp.route('/profile', methods=['GET', 'POST'])
@login_required()
def profile():
    user = get_current_user()
    if request.method == 'POST':
        name = request.form['name'].strip()
        if len(name) < 2:
            flash('Enter your name', 'danger')
        else:
            user.name = name
            user.phone = request.form.get('phone', '').strip()
            user.department = request.form.get('department', '').strip()
            db.session.commit()
            flash('Profile updated successfully', 'success')
        return redirect(url_for('routes.profile'))
    return render_template('profile.html', user=user)


@bp.route('/search')
@login_required()
def search():
    """the 'Search anything here' box of the navbar"""
    user = get_current_user()
    q = request.args.get('q', '').strip()
    results = {}
    if q:
        like = '%' + q + '%'
        exams = Examination.query.join(Course, Examination.course_id == Course.id).filter(
            or_(Examination.name.like(like), Course.name.like(like), Course.code.like(like)))
        if user.role == 'student':
            exams = exams.filter(Examination.status != 'Draft')
        if user.role == 'examiner':
            exams = exams.filter(Examination.id.in_([e.id for e in user.assigned_exams]))
        results['exams'] = exams.all()
        if user.role == 'admin':
            people = or_(User.name.like(like), User.email.like(like))
            results['students'] = User.query.filter(User.role == 'student', people).all()
            results['examiners'] = User.query.filter(User.role == 'examiner', people).all()
    return render_template('search.html', q=q, results=results)


# ======================================================== small JSON API (needs login, same as the website)
@bp.route('/api/exams')
@login_required()
def api_exams():
    exams = Examination.query.filter(Examination.status != 'Draft').all()
    return jsonify([{'id': e.id, 'course': e.course.code, 'name': e.name, 'type': e.exam_type,
                     'duration': e.duration, 'max_marks': e.max_marks, 'status': e.status} for e in exams])


@bp.route('/api/exams/<int:exam_id>/slots')
@login_required()
def api_slots(exam_id):
    slots = Slot.query.filter(Slot.examination_id == exam_id, Slot.status != 'Cancelled').all()
    return jsonify([{'id': s.id, 'date': s.slot_date.isoformat(), 'start': s.start_time.strftime('%H:%M'),
                     'end': s.end_time.strftime('%H:%M'), 'examiner': s.examiner.name,
                     'available': s.available, 'status': s.status} for s in slots])
