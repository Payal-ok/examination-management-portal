from flask import Flask ,render_template
app=Flask(__name__)
import config
import database

import routes




from admin_routes import bp as admin_bp
from examiner_routes import bp as examiner_bp
from student_routes import bp as student_bp

app.register_blueprint(admin_bp)
app.register_blueprint(examiner_bp)
app.register_blueprint(student_bp)


if __name__ == "__main__":
    app.run(debug=True,port=5001)