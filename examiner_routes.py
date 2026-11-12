from flask import Blueprint, render_template
from helpers import login_required

bp = Blueprint('admin', __name__, url_prefix='/examiner')


@bp.route('/')
@login_required('examiner')
def dashboard():
    return render_template('examiner/dashboard.html')