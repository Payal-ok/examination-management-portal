import os
from dotenv import load_dotenv



load_dotenv()
SECRET_KEY=os.getenv('SECRET_KEY','This_is_example_0999')
SQLALCHEMY_DATABASE_URI=os.getenv('SQLALCHEMY_DATABASE_URI','sqlite:///db.sqlite3')
SQLALCHEMY_TRACK_MODIFICATIONS=False