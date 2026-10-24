from dotenv import load_dotenv
import os
from app import app

load_dotenv()
app.config['SECRET_KEY']=os.getenv("SECRET_KEY")
app.config['SQLALCHEMY_DATABASE_URI']=os.environ.get('SQLALCHEMY_DATABASE_URI')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS']=os.environ.get('SQLALCHEMY_TRACK_MODIFICATIONS')