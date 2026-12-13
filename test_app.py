import re
import unittest

from werkzeug.security import generate_password_hash, check_password_hash
from main import create_app, db, User, Task


class TodoTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': 'test-only-secret',
            'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
            'WTF_CSRF_ENABLED': False,
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            alice = User(username='alice123', password=generate_password_hash('password123'))
            bob = User(username='bob12345', password=generate_password_hash('password123'))
            db.session.add_all([alice, bob])
            db.session.flush()
            self.alice, self.bob = alice.id, bob.id
            task = Task(user_id=bob.id, title='Private task', description='Private notes',
                        date='2027-01-02T10:00')
            db.session.add(task)
            db.session.flush()
            self.bob_task = task.id
            db.session.commit()

    def login(self):
        response = self.client.post('/login', data={
            'username': 'alice123', 'password': 'password123'})
        self.assertEqual(response.status_code, 302)

    def valid_task(self):
        return {'task_title': 'Study', 'task_description': 'Review chapter one',
                'task_date': '2027-01-01T10:30'}

    def test_public_pages_and_authentication_required(self):
        for path in ('/', '/login', '/signup'):
            self.assertEqual(self.client.get(path).status_code, 200)
        for path in (f'/todo-list/{self.alice}', f'/add-new-task/{self.alice}',
                     f'/view-statics/{self.alice}'):
            self.assertEqual(self.client.get(path).status_code, 302)

    def test_signup_and_password_hash(self):
        response = self.client.post('/signup', data={
            'username': 'newuser', 'password': 'newpassword123',
            'confirm_password': 'newpassword123'})
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            user = db.session.scalar(db.select(User).where(User.username == 'newuser'))
            self.assertTrue(user.password.startswith('scrypt:'))
            self.assertTrue(check_password_hash(user.password, 'newpassword123'))

    def test_signup_duplicate_and_mismatch(self):
        for username, confirmation in [('alice123', 'newpassword123'), ('newuser', 'different')]:
            response = self.client.post('/signup', data={
                'username': username, 'password': 'newpassword123',
                'confirm_password': confirmation})
            self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertEqual(db.session.scalar(db.select(db.func.count(User.id))), 2)

    def test_wrong_password(self):
        response = self.client.post('/login', data={
            'username': 'alice123', 'password': 'incorrect'})
        self.assertIn(b'Invalid username or password', response.data)
        self.assertEqual(self.client.get(f'/todo-list/{self.alice}').status_code, 302)

    def test_legacy_password_upgrade(self):
        with self.app.app_context():
            user = db.session.get(User, self.alice)
            user.password = generate_password_hash('password123', method='pbkdf2:sha1:1000')
            db.session.commit()
        self.login()
        with self.app.app_context():
            self.assertTrue(db.session.get(User, self.alice).password.startswith('scrypt:'))

    def test_cross_account_access(self):
        self.login()
        for path in (f'/todo-list/{self.bob}', f'/view-statics/{self.bob}',
                     f'/add-new-task/{self.bob}', f'/edit-task/{self.bob}/{self.bob_task}'):
            self.assertEqual(self.client.get(path).status_code, 403)
        for path in (f'/add-new-task/{self.bob}', f'/edit-task/{self.bob}/{self.bob_task}',
                     f'/delete-task/{self.bob}/{self.bob_task}',
                     f'/change-task-state/{self.bob}/{self.bob_task}'):
            self.assertEqual(self.client.post(path, data=self.valid_task()).status_code, 403)
        for action in ('edit-task', 'delete-task', 'change-task-state'):
            self.assertEqual(self.client.post(f'/{action}/{self.alice}/{self.bob_task}',
                                             data=self.valid_task()).status_code, 404)
        with self.app.app_context():
            task = db.session.get(Task, self.bob_task)
            self.assertEqual((task.title, task.state), ('Private task', 'Not Completed'))
            self.assertEqual(db.session.scalar(db.select(db.func.count(Task.id))), 1)

    def test_own_task_lifecycle_and_statistics(self):
        self.login()
        self.assertEqual(self.client.post(f'/add-new-task/{self.alice}', data=self.valid_task()).status_code, 302)
        with self.app.app_context():
            task = db.session.scalar(db.select(Task).where(Task.user_id == self.alice))
            task_id = task.id
        listing = self.client.get(f'/todo-list/{self.alice}')
        self.assertIn(b'Study', listing.data)
        self.assertNotIn(b'Private task', listing.data)
        self.assertEqual(self.client.get(f'/edit-task/{self.alice}/{task_id}').status_code, 200)
        data = self.valid_task()
        data['task_title'] = 'Updated'
        self.assertEqual(self.client.post(f'/edit-task/{self.alice}/{task_id}', data=data).status_code, 302)
        self.assertEqual(self.client.post(f'/change-task-state/{self.alice}/{task_id}').status_code, 302)
        stats = self.client.get(f'/view-statics/{self.alice}').get_json()['stats']
        self.assertEqual(stats['Tasks Completed'], 1)
        self.assertEqual(stats['Commitment Rate'], '100.000 %')
        self.assertEqual(self.client.post(f'/change-task-state/{self.alice}/{task_id}').status_code, 302)
        self.assertEqual(self.client.post(f'/delete-task/{self.alice}/{task_id}').status_code, 302)
        self.assertEqual(self.client.get(f'/view-statics/{self.alice}').get_json()['stats']['All Tasks'], 0)

    def test_invalid_task_values(self):
        self.login()
        for field, value in [('task_title', ' '), ('task_title', 'x' * 501),
                             ('task_description', 'x' * 1001), ('task_date', '2027-02-30T12:00'),
                             ('task_date', 'not a date')]:
            data = self.valid_task()
            data[field] = value
            self.assertEqual(self.client.post(f'/add-new-task/{self.alice}', data=data).status_code, 400)
        with self.app.app_context():
            self.assertIsNone(db.session.scalar(db.select(Task).where(Task.user_id == self.alice)))

    def test_get_cannot_change_state(self):
        self.login()
        for path in ('/logout', f'/delete-task/{self.alice}/1',
                     f'/change-task-state/{self.alice}/1'):
            self.assertEqual(self.client.get(path).status_code, 405)
        self.assertEqual(self.client.post('/logout').status_code, 302)
        self.assertEqual(self.client.get(f'/todo-list/{self.alice}').status_code, 302)

    def test_csrf_required(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(self.client.post('/login', data={
            'username': 'alice123', 'password': 'password123'}).status_code, 400)
        page = self.client.get('/login').get_data(as_text=True)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)
        response = self.client.post('/login', data={
            'username': 'alice123', 'password': 'password123', 'csrf_token': token})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.post(f'/add-new-task/{self.alice}', data=self.valid_task()).status_code, 400)


if __name__ == '__main__':
    unittest.main()
