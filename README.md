# Todo List Website

A Flask web application for managing personal tasks with user accounts, persistent SQLite storage, due dates, completion tracking and JSON statistics. Each account can access only its own tasks.

## Features

- Account registration, login and logout.
- Password hashing using Werkzeug (scrypt for new accounts).
- Create, view, edit, complete, reopen and delete tasks.
- Sort tasks by due date and track completion statistics.
- Server-side input validation, per-user authorization and CSRF-protected POST actions.
- Persistent storage through Flask-SQLAlchemy.

## Technology stack

| Technology | Purpose |
| --- | --- |
| Python / Flask | Routing and application logic |
| Flask-Login | Session-based authentication |
| Flask-SQLAlchemy / SQLAlchemy | Database models and queries |
| SQLite | Default local database |
| Flask-WTF / WTForms | Form validation and CSRF protection |
| Werkzeug | Password hashing |
| Jinja2 / Bootstrap-Flask | HTML rendering and forms |

## Installation

Python 3.11 or 3.12 is recommended.

```bash
git clone https://github.com/AmirrezaBah/todo-list-website.git
cd todo-list-website
python -m venv .venv
```

Activate on Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
python -m pip check
```

## Run locally

```bash
python main.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Register an account, then use the navigation menu to add, edit and manage tasks. The statistics page returns JSON counts and a completion percentage.

The application creates missing database tables automatically. The default database is `instance/all_tasks.db`, which is excluded from Git. Existing databases retain the original table and column names; back up your database before updating.

## Configuration

| Environment variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Persistent private key for sessions and CSRF tokens |
| `DB_URI` | SQLAlchemy database URI; defaults to `sqlite:///all_tasks.db` |

If no secret is supplied, a random one is generated for local execution. Sessions become invalid after a restart. To keep them stable, set your own secret before launching. Do not commit credentials.

PowerShell example:

```powershell
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python main.py
```

Linux/macOS example:

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python main.py
```

The app reads environment variables directly; it does not automatically load a .env file. Alternative database backends require their corresponding drivers and configuration.

## Database structure

| Model | Fields |
| --- | --- |
| User | ID, unique username, password hash |
| Task | ID, owner ID, title, description, due date/time, completion state |

One user may own multiple tasks. User ownership is enforced on every task-related route. Existing supported legacy password hashes are upgraded on successful authentication. Due dates are stored as local date/time strings to preserve the original schema; no timezone conversion is performed.

## Routes

| Route | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Homepage |
| `/signup`, `/login` | GET / POST | Registration and authentication |
| `/logout` | POST | End the authenticated session |
| `/todo-list/<user_id>` | GET | List owned tasks |
| `/add-new-task/<user_id>` | GET / POST | Create a task |
| `/edit-task/<user_id>/<task_id>` | GET / POST | Edit an owned task |
| `/delete-task/<user_id>/<task_id>` | POST | Delete an owned task |
| `/change-task-state/<user_id>/<task_id>` | POST | Toggle completion |
| `/view-statics/<user_id>` | GET | Completion statistics (original route retained) |

Requests for another account are rejected with HTTP 403. Requests for a nonexistent task or a task outside the current account under its own user ID return 404. Missing or invalid CSRF tokens return 400. Invalid task form values return 400 with feedback.

## Tests

```bash
python -m unittest -v
```

The regression suite uses isolated in-memory SQLite databases and Flask's test client. It covers registration, login, legacy password upgrades, account isolation, task lifecycle, statistics, input validation, POST-only actions and CSRF protection. It does not modify the local application database.

## Project structure

| Path | Responsibility |
| --- | --- |
| `main.py` | Application factory, models, forms and routes |
| `templates/` | Original website layout, authentication and task pages |
| `static/` | Original CSS, JavaScript and image assets |
| `test_app.py` | Authentication and task-management regression tests |
| `requirements.txt` | Direct Python dependency constraints |

## Scope and limitations

This is a local educational application, not an audited production service. Debug mode is off by default. A public deployment would additionally require HTTPS, secure-cookie configuration, a production WSGI server, authentication rate limiting, database migrations, monitoring and a security review. The original interface uses some third-party hosted artwork, fonts and scripts; their availability is not guaranteed. The original frontend theme and attribution are retained.

## Author

Amirreza Bahmani
