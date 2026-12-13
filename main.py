import datetime as dt
import os
import secrets

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_bootstrap import Bootstrap5
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm, CSRFProtect
from sqlalchemy import ForeignKey, String, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from werkzeug.security import generate_password_hash, check_password_hash
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, EqualTo, Length

class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
login_manager = LoginManager()
login_manager.login_view = 'login'


class User(db.Model, UserMixin):
    __tablename__ = 'user'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(500), nullable=False)
    tasks: Mapped[list["Task"]] = relationship(back_populates='parent')


class Task(db.Model):
    __tablename__ = 'tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('user.id'))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=True)
    date: Mapped[str] = mapped_column(String(250), nullable=False)
    state: Mapped[str] = mapped_column(String(250), nullable=False, default='Not Completed')
    parent: Mapped["User"] = relationship(back_populates='tasks')


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=6, max=18)])
    password = PasswordField('Password', validators=[DataRequired(), Length(max=128)])
    submit = SubmitField('Login')


class SignupForm(LoginForm):
    password = PasswordField('Password', validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField('Confirm password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Sign up')


def require_owner(user_id):
    if user_id != current_user.id:
        abort(403)


def owned_task(user_id, task_id):
    require_owner(user_id)
    return db.first_or_404(db.select(Task).where(Task.id == task_id, Task.user_id == current_user.id))


def task_values(form):
    title = form.get('task_title', '').strip()
    description = form.get('task_description', '').strip()
    date = form.get('task_date', '').strip()
    if not title or len(title) > 500:
        raise ValueError('Enter a title of 1–500 characters.')
    if len(description) > 1000:
        raise ValueError('Description must be at most 1000 characters.')
    try:
        parsed = dt.datetime.strptime(date, '%Y-%m-%dT%H:%M')
        if parsed.strftime('%Y-%m-%dT%H:%M') != date:
            raise ValueError
    except ValueError:
        raise ValueError('Enter a valid due date and time.') from None
    return dict(title=title, description=description, date=date)


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.getenv('DB_URI', 'sqlite:///all_tasks.db'),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
    )
    if config:
        app.config.update(config)
    db.init_app(app)
    login_manager.init_app(app)
    Bootstrap5(app)
    CSRFProtect(app)

    @app.context_processor
    def common_context():
        return dict(year=dt.datetime.now().year, user=current_user)

    @app.route('/')
    def homepage():
        return render_template('index.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('homepage'))
        form = LoginForm()
        if form.validate_on_submit():
            user = db.session.scalar(db.select(User).where(User.username == form.username.data))
            if user is not None and check_password_hash(user.password, form.password.data):
                # Upgrade the old application's PBKDF2 hashes after successful login.
                if not user.password.startswith('scrypt:'):
                    user.password = generate_password_hash(form.password.data)
                    db.session.commit()
                login_user(user)
                return redirect(url_for('homepage'))
            flash('Invalid username or password.')
        return render_template('login.html', form=form)

    @app.route('/signup', methods=['GET', 'POST'])
    def signup():
        if current_user.is_authenticated:
            return redirect(url_for('homepage'))
        form = SignupForm()
        if form.validate_on_submit():
            user = User(username=form.username.data, password=generate_password_hash(form.password.data))
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash('Username already in use. Choose another username.')
            else:
                login_user(user)
                return redirect(url_for('homepage'))
        return render_template('signup.html', form=form)

    @app.post('/logout')
    @login_required
    def logout():
        logout_user()
        return redirect(url_for('homepage'))

    @app.route('/todo-list/<int:user_id>')
    @login_required
    def view_tasks(user_id):
        require_owner(user_id)
        tasks = db.session.scalars(db.select(Task).where(Task.user_id == current_user.id)
                                   .order_by(Task.date, Task.id)).all()
        return render_template('view_all_tasks.html', tasks=tasks)

    @app.route('/add-new-task/<int:user_id>', methods=['GET', 'POST'])
    @login_required
    def add_new_task(user_id):
        require_owner(user_id)
        if request.method == 'POST':
            try:
                values = task_values(request.form)
            except ValueError as error:
                flash(str(error))
                return render_template('add_new_task.html', task=None, values=request.form), 400
            db.session.add(Task(user_id=current_user.id, **values))
            db.session.commit()
            return redirect(url_for('view_tasks', user_id=current_user.id))
        return render_template('add_new_task.html', task=None, values=None)

    @app.post('/delete-task/<int:user_id>/<int:task_id>')
    @login_required
    def delete_task(user_id, task_id):
        db.session.delete(owned_task(user_id, task_id))
        db.session.commit()
        return redirect(url_for('view_tasks', user_id=current_user.id))

    @app.route('/edit-task/<int:user_id>/<int:task_id>', methods=['GET', 'POST'])
    @login_required
    def update_task(user_id, task_id):
        task = owned_task(user_id, task_id)
        if request.method == 'POST':
            try:
                values = task_values(request.form)
            except ValueError as error:
                flash(str(error))
                return render_template('add_new_task.html', task=task, values=request.form), 400
            for key, value in values.items():
                setattr(task, key, value)
            db.session.commit()
            return redirect(url_for('view_tasks', user_id=current_user.id))
        return render_template('add_new_task.html', task=task, values=None)

    @app.post('/change-task-state/<int:user_id>/<int:task_id>')
    @login_required
    def change_task_state(user_id, task_id):
        task = owned_task(user_id, task_id)
        task.state = 'Not Completed' if task.state == 'Completed' else 'Completed'
        db.session.commit()
        return redirect(url_for('view_tasks', user_id=current_user.id))

    @app.route('/view-statics/<int:user_id>')
    @login_required
    def view_statics(user_id):
        require_owner(user_id)
        total = db.session.scalar(db.select(func.count(Task.id)).where(Task.user_id == current_user.id))
        completed = db.session.scalar(db.select(func.count(Task.id)).where(
            Task.user_id == current_user.id, Task.state == 'Completed'))
        rate = 100 * completed / total if total else 0
        return jsonify(stats={'User': current_user.username, 'All Tasks': total,
                              'Tasks Completed': completed, 'Tasks Remaining': total - completed,
                              'Commitment Rate': f'{rate:.3f} %'})

    with app.app_context():
        db.create_all()
    return app


if __name__ == '__main__':
    create_app().run()
