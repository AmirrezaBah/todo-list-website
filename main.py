from flask import Flask, render_template, flash, url_for, redirect
from flask_bootstrap import Bootstrap5
import os
import datetime as dt
from flask_login import LoginManager, current_user, UserMixin, login_required, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Length
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import generate_password_hash, check_password_hash

login_manager = LoginManager()
year = dt.datetime.now().year

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
login_manager.init_app(app)
bootstrap = Bootstrap5(app)

class Base(DeclarativeBase):
  pass

db = SQLAlchemy(model_class=Base)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get('DB_URI', "sqlite:///all_tasks.db")
db.init_app(app)

class User(db.Model, UserMixin):
    __tablename__ = 'user'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(500), unique=True, nullable = False)
    password: Mapped[str] = mapped_column(String(500), nullable = False)
    tasks: Mapped[list["Task"]] = relationship(back_populates="parent")

class Task(db.Model):
    __tablename__ = 'tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    description: Mapped[str] = mapped_column(String(500), nullable = False)
    date: Mapped[str] = mapped_column(String(250), nullable = False)
    parent: Mapped["User"] = relationship(back_populates="tasks")

@login_manager.user_loader
def load_user(user_id):
    return db.get_or_404(User, user_id)

class LoginSignupForm(FlaskForm):
    username = StringField(label = 'Username: ', validators = [DataRequired(), Length(min = 6, max = 18)])
    password = StringField(label = 'Password: ', validators = [DataRequired(), Length(min = 8, max = 24)])
    confirm_password = PasswordField(label = 'Confirm Password: ', validators = [DataRequired()])
    login_setup = SubmitField(label = 'Login / Signup')

def get_form_info(form:LoginSignupForm):
    input_username = form.username.data
    input_password = form.password.data
    input_confirm_password = form.confirm_password.data
    username_in_use = db.session.execute(
        db.select(User).where(User.username == input_username)
    ).scalar()
    return username_in_use, input_password, input_confirm_password



with app.app_context():
    db.create_all()

@app.route('/')
def homepage():
    return render_template('index.html', year = year)

@app.route('/login', methods = ['GET', 'POST'])
def login():
    login_form = LoginSignupForm()
    if login_form.validate_on_submit():
        result = get_form_info(form = login_form)
        if result[0] is None:
            flash(f'Username Not Associated with Any Accounts.\n'
                  f'<a href={url_for("signup")}>Signup Now</a> or Try Again.')
        else:
            if result[1] != result[2]:
                flash("Password and Confirmation Don't Match."
                      " Please Try Again.")
            else:
                if check_password_hash(pwhash = result[0].password,
                                       password = result[1]):
                    login_user(result[0])
                    return redirect(url_for('homepage'))
                else:
                    flash('Password Incorrect. Please Try Again.')

    return render_template('login.html', form = login_form)

@app.route('/signup', methods = ['GET', 'POST'])
def signup():
    signup_form = LoginSignupForm()
    if signup_form.validate_on_submit():
        result = get_form_info(form = signup_form)
        if result[0] is not None:
            flash(f'Username Already in Use\n'
                  f'<a href = {url_for('login')}> Login Now </a>'
                  f' Or Choose Another Username')
        else:
            if result[1] != result[2]:
                flash("Password and Confirmation Don't Match."
                      " Please Try Again.")
            else:
                password_hashed_salted = generate_password_hash(result[1],
                                                                method = 'pbkdf2:sha1',
                                                                salt_length = 10)
                # noinspection PyArgumentList
                new_user = User(username = result[3],
                                password = password_hashed_salted)
                db.session.add(new_user)
                db.session.commit()
                login_user(new_user)
                return redirect(url_for('homepage'))
    return render_template('signup.html', form = signup_form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('homepage'))


if __name__ == '__main__':
    app.run(debug = True)