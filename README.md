# examination-management-portal
 A flask web application that allows Admin, Examiners, and Students to interact with the system based on their roles


Admin: configures courses,examination and rubrics

Examiners:create exam slots and evaluate students

Students: book slots and view published results.


## Requirements
  - python 3.10 or newer

## how to run
1. create a virtual environment
   - python -m venv venv

2. activate the virtual environment
   - venv/Scripts/activate

3. install the libraries
pip install -r requirements.txt

4. start the app
python app.py

Open http://127.0.0.1:5001 in your browser.

The database (instance.db.sqlite3) and the admin account are created automatically the first time the app starts

## Login details

admin: email-admin@emp.com | pass-admin123

Examiner(demo)-meera@emp.com,vikram@emp.com,suresh@emp.com,rahul@emp.com | pass123|
`meera@emp.com`(pass123) is a pending examiner- log in as admin and approve her.

student(demo)-riya@emp.com, arjun@emp.com, sneha@emp.com, karan@emp.com, priya@emp.com,rohan@emp.com,ananya@emp.com | student@123 |


`Admin` is never registered from the website
`Examiners and Students`  use Register page (examiner wait for admin approval).

# Project structure

app.py            starts the app, registers the blueprints, creates tables + admin
config.py         secret key and database settings
database.py       all SQLAlchemy models (User, Course, Exam, Rubric, Slot, Booking, Score)
routes/           routes.py (login, register, profile ) | admin_routes.py | examiner_routes.py | student_routes.py
rules.py           rules (slot/booking windows, no overbooking, evaluation checks)
templates/        Jinja2 pages: admin/ examiner/ student/ + shared layout, navbar, login, register
static/style.css  styling

## To reset the database
 stop the app and delete `instance/db.sqlite3` ,then run `python app.py` again.

