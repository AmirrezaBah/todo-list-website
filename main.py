from flask import Flask, render_template
from flask_bootstrap import Bootstrap5
import os
import datetime as dt
from flask_login import LoginManager, current_user, UserMixin
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Length
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

login_manager = LoginManager()
year = dt.datetime.now().year

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

bootstrap = Bootstrap5(app)

class LoginSignupForm(FlaskForm):
    username = StringField(label = 'Username: ', validators = [DataRequired(), Length(min = 6, max = 18)])
    password = StringField(label = 'Password: ', validators = [DataRequired(), Length(min = 8, max = 24)])
    confirm_password = PasswordField(label = 'Confirm Password: ', validators = [DataRequired()])
    login_setup = SubmitField(label = 'Login / Signup')

@app.route('/')
def homepage():
    return render_template('index.html', year = year)

@app.route('/login')
def login():
    login_form = LoginSignupForm()
    return render_template('login.html', form = login_form)

@app.route('/signup')
def signup():
    signup_form = LoginSignupForm()
    return render_template('signup.html', form = signup_form)


if __name__ == '__main__':
    app.run(debug = True)