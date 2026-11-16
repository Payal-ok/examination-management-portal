from functools import wraps
from flask import Blueprint, render_template, request, flash, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import db, User
from datetime import date
from rules import TYPES, ADMIN_STATUSES, open_for, editable, removable, published

bp = Blueprint('routes', __name__)

HOME = {'admin': 'admin.dashboard', 'examiner': 'examiner.dashboard', 'student': 'student.dashboard'}


# ====== helpers used by every page =====
def f(key):
    """one value of the submitted form, without extra spaces"""
    return request.form.get(key, '').strip()


def get_current_user():
    return db.session.get(User, session.get('uid') or 0)


def role_required(role):
    """@role_required('admin') = only admin. The logged in user is given to the page as `me`."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            me = get_current_user()
            if not me or me.role != role or (role == 'examiner' and me.status != 'approved'):
                flash('Please log in with an authorised account.', 'warning')
                return redirect(url_for('routes.login'))
            return view(me, *args, **kwargs)
        return wrapped
    return decorator


@bp.app_context_processor
def inject():
    
    return {'current_user': get_current_user(), 'TYPES': TYPES, 'STATUSES': ADMIN_STATUSES, 'today': date.today(),
            'open_for': open_for, 'editable': editable, 'removable': removable, 'published': published}


# ================= pages for everyone ==================
@bp.route('/')
def index():
    user = get_current_user()
    if user:
        return redirect(url_for(HOME[user.role]))
    return render_template('index.html')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=f('email')).first()
        if not user or not check_password_hash(user.password, f('password')):
            flash('Invalid email or password.', 'danger')
        elif user.role == 'examiner' and user.status != 'approved':
            flash('Your examiner account is ' + user.status + '. Admin approval is required.', 'warning')
        else:
            session['uid'] = user.id
            return redirect(url_for(HOME[user.role]))
    return render_template('login.html')


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        if f('password') != request.form.get('confirm_password', '').strip():
            flash('The two passwords do not match.', 'danger')
        elif User.query.filter_by(email=f('email')).first():
            flash('Email already registered.', 'danger')
        else:
            role = 'examiner' if f('role') == 'examiner' else 'student'
            db.session.add(User(name=f('name'), email=f('email'), password=generate_password_hash(f('password')),
                                role=role, phone=f('phone'), department=f('department'),
                                status='pending' if role == 'examiner' else 'active'))
            db.session.commit()
            flash('Registered. ' + ('Wait for the admin to approve your account.' if role == 'examiner' else 'You can log in now.'), 'success')
            return redirect(url_for('routes.login'))
    return render_template('register.html')


@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('routes.login'))


@bp.route('/profile', methods=['GET', 'POST'])
def profile():
    user = get_current_user()
    if not user:
        return redirect(url_for('routes.login'))
    if request.method == 'POST':
        user.name, user.phone, user.department = f('name'), f('phone'), f('department')
        db.session.commit()
        flash('Profile updated.', 'success')
    return render_template('profile.html', user=user)
