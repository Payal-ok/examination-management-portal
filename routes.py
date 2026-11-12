from flask import render_template, request, flash, redirect, url_for, session
from database import db, User
from app import app
from helpers import get_current_user


@app.context_processor
def inject_user():
    # lets navbar.html know who is logged in
    return {'current_user': get_current_user()}


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']

        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(password):
            flash('Incorrect email or password', 'danger')
            return redirect(url_for('login'))

        if user.status == 'pending':
            flash('Your account is waiting for Admin approval', 'warning')
            return redirect(url_for('login'))

        if user.status == 'inactive':
            flash('Your account is deactivated', 'danger')
            return redirect(url_for('login'))

        session['user_id'] = user.id
        flash('Logged in successfully', 'success')

        # send each role to its own dashboard
        if user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif user.role == 'examiner':
            return redirect(url_for('examiner.dashboard'))
        return redirect(url_for('student.dashboard'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Logged out', 'info')
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        confirm = request.form['confirm_password']
        role = request.form['role']
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()

        if len(name) < 2 or '@' not in email:
            flash('Enter your name and a valid email', 'danger')
            return redirect(url_for('register'))
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'danger')
            return redirect(url_for('register'))
        if password != confirm:
            flash('Passwords do not match', 'danger')
            return redirect(url_for('register'))
        if role not in ('student', 'examiner'):
            flash('Choose student or examiner', 'danger')
            return redirect(url_for('register'))
        if role == 'examiner' and not department:
            flash('Examiners must enter a department', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('This email is already registered', 'danger')
            return redirect(url_for('register'))

        status = 'pending' if role == 'examiner' else 'active'
        user = User(name=name, email=email, password=password, role=role,
                    phone=phone, department=department, status=status)
        db.session.add(user)
        db.session.commit()

        flash('Registered successfully. Please log in', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')