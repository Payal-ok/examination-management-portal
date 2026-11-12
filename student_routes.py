from flask import Blueprint, render_template
from helpers import login_required

bp = Blueprint('admin', __name__, url_prefix='/student')


@bp.route('/')
@login_required('student')
def dashboard():
    return render_template('student/dashboard.html')