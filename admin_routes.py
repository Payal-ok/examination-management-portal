from flask import Blueprint, render_template
from helpers import login_required

bp = Blueprint('admin', __name__, url_prefix='/admin')


@bp.route('/')
@login_required('admin')
def dashboard():
    return render_template('admin/dashboard.html')