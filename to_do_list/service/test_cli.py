import json
import os
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from . import __version__, cli
from .models import Task


class TaskCommandTests(TestCase):
    password = 'An example password for tests'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('alex', password=cls.password)
        cls.other = User.objects.create_user('sam', password=cls.password)

    def run_command(self, *args, code=0, password=None):
        stdout, stderr = StringIO(), StringIO()
        stream = StringIO((self.password if password is None else password) + '\n')
        with patch('sys.stdin', stream), redirect_stdout(stdout), redirect_stderr(stderr):
            result = cli.main(list(args))
        self.assertEqual(result, code, stderr.getvalue())
        if code:
            self.assertEqual(stdout.getvalue(), '')
            return stderr.getvalue()
        self.assertEqual(stderr.getvalue(), '')
        return stdout.getvalue()

    def as_json(self, *args, code=0, user='alex', password=None):
        result = self.run_command('--json', '--user', user, '--password-stdin', *args,
                                  code=code, password=password)
        return json.loads(result)

    def test_version_and_help_need_no_login(self):
        for argument, expected in (('--version', __version__), ('--help', 'complete')):
            stdout = StringIO()
            with redirect_stdout(stdout), self.assertRaises(SystemExit) as status:
                cli.main([argument])
            self.assertEqual(status.exception.code, 0)
            self.assertIn(expected, stdout.getvalue())

    def test_command_changes_are_visible_in_profile_api(self):
        self.client.force_login(self.user)
        task = self.as_json('add', 'Check shared data', '-c', 'education', '-d', 'Multiple\nlines')['task']
        task_id = str(task['id'])
        path = f'/tasks/{task_id}/'
        self.assertEqual(self.client.get(path).json(), {'task': task})
        self.assertEqual(self.client.get('/tasks/').json(), self.as_json('list'))
        self.assertEqual(self.as_json('list', '-c', 'work'), {'tasks': []})
        self.client.put(path + 'update/', {'title': 'From the web'}, content_type='application/json')
        self.assertEqual(self.as_json('show', task_id)['task']['title'], 'From the web')
        updated = self.as_json('update', task_id, '-s', 'in_progress')['task']
        self.assertEqual(updated['description'], 'Multiple\nlines')
        self.assertEqual(updated['status'], 'in_progress')
        self.as_json('complete', task_id)
        self.assertEqual(self.client.get('/tasks/').json(), {'tasks': []})
        archived = self.as_json('list', '--status', 'completed')['tasks']
        self.assertEqual([t['id'] for t in archived], [task['id']])
        self.assertEqual(self.as_json('list', '--all')['tasks'], archived)

    def test_ownership_matches_the_api(self):
        task = Task.objects.create(user=self.other, title='Private')
        task_id = str(task.pk)
        self.assertEqual(self.as_json('list', '--all'), {'tasks': []})
        for command in (['show', task_id], ['update', task_id, '--title', 'New'],
                        ['complete', task_id], ['delete', task_id, '--yes']):
            with self.subTest(command=command):
                self.assertIn('error', self.as_json(*command, code=4))
        task.refresh_from_db()
        self.assertEqual((task.title, task.status), ('Private', 'pending'))

    def test_validation_and_authentication_exit_codes(self):
        for args in (['show', '0'], ['add', ' '], ['update', '2'],
                     ['list', '--status', 'missing'], ['list', '--all', '-s', 'pending']):
            with self.subTest(args=args):
                self.assertIn('error', self.as_json(*args, code=2))
        with patch.dict(os.environ, {'TODO_USER': ''}):
            self.assertIn('--user', self.run_command('list', code=2))
        self.assertIn('--password-stdin', self.run_command('list', '--user', 'alex', code=2))
        self.assertIn('error', self.as_json('list', password='Incorrect', code=3))
        self.assertIn('error', self.as_json('list', password='', code=3))
        self.user.is_active = False
        self.user.save()
        self.assertIn('error', self.as_json('list', code=3))

    def test_flags_after_the_command_and_default_username(self):
        with patch.dict(os.environ, {'TODO_USER': 'alex'}):
            result = self.run_command('add', 'Default category', '--json', '--password-stdin')
            self.assertEqual(json.loads(result)['task']['category'], 'work')
            self.assertIn('Default category', self.run_command('list', '--password-stdin'))

    def test_confirmed_delete_only(self):
        task = Task.objects.create(user=self.user, title='Temporary')
        task_id = str(task.pk)
        self.assertIn('--yes', self.as_json('delete', task_id, code=2)['error'])
        self.assertTrue(Task.objects.filter(pk=task.pk).exists())
        self.assertEqual(self.as_json('delete', task_id, '--yes'), {'deleted': task.pk})
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())

    def test_export_has_dates_and_never_overwrites(self):
        Task.objects.create(user=self.user, title='Team café', status='completed')
        Task.objects.create(user=self.other, title='Private')
        exported = self.as_json('export')
        self.assertEqual([task['title'] for task in exported['tasks']], ['Team café'])
        self.assertIn('created_at', exported['tasks'][0])
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'work.json'
            self.assertEqual(self.as_json('export', '-o', str(path))['exported'], 1)
            self.assertIn('error', self.as_json('export', '-o', str(path), code=1))
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), exported)

    def test_custom_categories(self):
        rows = self.as_json('category', 'add', 'Travel')['categories']
        key = rows[-1]['key']
        self.as_json('category', 'move', 'Travel', '1')
        self.assertEqual(self.as_json('category', 'list')['categories'][0]['key'], key)
        task = self.as_json('add', 'Tickets', '-c', 'Travel')['task']
        self.as_json('category', 'rename', key, 'Trips')
        self.assertEqual(self.as_json('list', '-c', 'Trips')['tasks'][0]['id'], task['id'])
        self.as_json('category', 'delete', key, code=2)
        self.as_json('update', str(task['id']), '-c', 'work')
        self.as_json('category', 'delete', key)
