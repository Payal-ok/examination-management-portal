from flask import Flask
from database import db, create_admin
from rules import sync_exam_statuses
from routes.routes import bp as routes_bp
from routes.admin_routes import bp as admin_bp
from routes.examiner_routes import bp as examiner_bp
from routes.student_routes import bp as student_bp

app = Flask(__name__)
app.config.from_object('config')
db.init_app(app)

app.register_blueprint(routes_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(examiner_bp)
app.register_blueprint(student_bp)

@app.before_request
def move_exams_forward():
    sync_exam_statuses()        # Slot Creation -> Booking Open -> Closed follows the exam dates


# create the tables and the first admin (the admin is never registered from the website)
with app.app_context():
    db.create_all()
    create_admin()

if __name__ == '__main__':
    app.run(debug=False, port=5001)
