from flask import Flask 
import config
from database import db,User 




from routes import bp as routes_bp
from admin_routes import bp as admin_bp
from examiner_routes import bp as examiner_bp
from student_routes import bp as student_bp


app = Flask(__name__)
app.config.from_object('config')
app.register_blueprint(routes_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(examiner_bp)
app.register_blueprint(student_bp)
db.init_app(app)

with app.app_context():
    db.create_all()
    if not User.query.filter_by(role='admin').first():
        db.session.add(User(name='Admin', email='admin@example.com', password='Admin@123', role='admin'))
        db.session.commit()
            
if __name__ == '__main__':
    app.run(debug=True, port=5001)

