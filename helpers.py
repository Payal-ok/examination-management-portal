from functools import wraps
from flask import session, redirect, url_for, flash, abort
from database import db, User


def get_current_user():
    user_id = session.get('user_id')
    if user_id is None:
        return None
    return db.session.get(User, user_id)


def login_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if user is None:
                flash('Please log in first', 'warning')
                return redirect(url_for('login'))
            if role and user.role != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator