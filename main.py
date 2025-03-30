from flask import Flask, render_template, flash, url_for, redirect, request, jsonify
from flask_bootstrap import Bootstrap5
import os
import datetime as dt
from flask_login import LoginManager, UserMixin, login_required, login_user, logout_user, current_user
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
    title: Mapped[str] = mapped_column(String(500), nullable = False)
    description: Mapped[str] = mapped_column(String(1000), nullable = True)
    date: Mapped[str] = mapped_column(String(250), nullable = False)
    state: Mapped[str] = mapped_column(String(250), nullable = False, default = 'Not Completed')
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
    return username_in_use, input_password, input_confirm_password, input_username

def get_user_info():
    if current_user.is_authenticated:
        return db.get_or_404(User, current_user.id)
    else:
        return



with app.app_context():
    db.create_all()

@app.route('/')
def homepage():
    return render_template('index.html',
                           year = year, user = get_user_info())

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

    return render_template('login.html',
                           form = login_form, year = year, user = get_user_info())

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
    return render_template('signup.html', form = signup_form,
                           year = year, user = get_user_info())

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('homepage'))

@app.route('/todo-list/<int:user_id>')
@login_required
def view_tasks(user_id):
    user_tasks = db.session.execute(db.select(Task).where(Task.user_id == user_id)).scalars().all()
    return render_template('view_all_tasks.html', year = year,
                           tasks = user_tasks, user = get_user_info())

@app.route('/add-new-task/<int:user_id>', methods=['GET', 'POST'])
@login_required
def add_new_task(user_id):
    if request.method == 'POST':
        new_task = Task(title = request.form.get('task_title'),
                        description = request.form.get('task_description') if
                        request.form.get('task_description') != '' else 'No Description',
                        date = request.form.get('task_date'),
                        user_id = user_id)
        db.session.add(new_task)
        db.session.commit()
        return redirect(url_for('view_tasks', user_id = current_user.id))
    return render_template('add_new_task.html', year = year,
                           user = get_user_info(), task = None)

@app.route('/delete-task/<int:user_id>/<int:task_id>')
@login_required
def delete_task(user_id, task_id):
    task_to_delete = db.session.execute(
        db.select(Task).where((Task.id == task_id) & (Task.user_id == user_id))
    ).scalar()
    db.session.delete(task_to_delete)
    db.session.commit()
    return redirect(url_for('view_tasks', user_id = current_user.id))

@app.route('/edit-task/<int:user_id>/<int:task_id>', methods = ['GET', 'POST'])
@login_required
def update_task(user_id, task_id):
    task_to_update = db.session.execute(
        db.select(Task).where((Task.id == task_id) & (Task.user_id == user_id))
    ).scalar()
    if request.method == 'POST':
        task_to_update.title = request.form.get('task_title')
        task_to_update.description = request.form.get('task_description')
        task_to_update.date = request.form.get('task_date')
        db.session.commit()
        return redirect(url_for('view_tasks', user_id = user_id))
    return render_template('add_new_task.html', task = task_to_update,
                            year = year, user = get_user_info())

@app.route('/change-task-state/<int:user_id>/<int:task_id>')
@login_required
def change_task_state(user_id, task_id):
    task_update_state = db.session.execute(
        db.select(Task).where((Task.id == task_id) & (Task.user_id == user_id))
    ).scalar()
    task_update_state.state = 'Completed' if task_update_state.state == 'Not Completed' else 'Not Completed'
    db.session.commit()
    return redirect(url_for('view_tasks', user_id = user_id))

@app.route('/view-statics/<int:user_id>')
@login_required
def view_statics(user_id):
    all_tasks = len(db.session.execute(db.select(Task).where(Task.user_id == user_id)).scalars().all())
    tasks_completed = len(db.session.execute(
        db.select(Task).where((Task.user_id == user_id) & (Task.state == 'Completed'))
    ).scalars().all())
    tasks_remaining = all_tasks - tasks_completed
    username = get_user_info()
    try:
        commitment_rate = float(tasks_completed / all_tasks * 100)
        return jsonify(stats = {'User': username.username,
                                'All Tasks' : all_tasks,
                                'Tasks Completed' : tasks_completed,
                                'Tasks Remaining' : tasks_remaining,
                                'Commitment Rate' : f'{commitment_rate:.3f} %'})
    except ZeroDivisionError:
        return jsonify(info = {'User' : username.username,
                               'Message' : 'User Has not Inputted Any Tasks Yet.'})




if __name__ == '__main__':
    app.run(debug = True)
