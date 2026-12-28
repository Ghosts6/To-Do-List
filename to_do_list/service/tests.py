from urllib.parse import urlsplit

from django.contrib.auth.models import User
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import FAQ, Task, UserProfile

# The test runner need not write a production asset manifest.
TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=TEST_STORAGES)
class PageTests(TestCase):
    def test_public_pages_and_error_handler(self):
        pages = {
            '/': 'home.html',
            '/home/': 'home.html',
            '/about_app/': 'about_app.html',
            '/faqs/': 'faqs.html',
            '/login/': 'login.html',
            '/forgot/': 'forgot.html',
            '/reset_pass_page/sample/token/': 'reset_pass.html',
            '/no-such-page/': '404.html',
        }
        for url, template in pages.items():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404 if template == '404.html' else 200)
                self.assertTemplateUsed(response, template)
                self.assertContains(response, 'css/tokens.css', status_code=response.status_code)

    def test_profile_sends_guests_to_the_actual_login_page(self):
        self.assertRedirects(self.client.get('/profile/'), '/login/?next=/profile/')
        response = self.client.get('/login/?next=/profile/')
        self.assertEqual(response.context['next_url'], '/profile/')
        for target in ('//example.org', 'https://example.org/', 'javascript:alert(1)'):
            with self.subTest(target=target):
                response = self.client.get('/login/', {'next': target})
                self.assertEqual(response.context['next_url'], reverse('home'))

    def test_empty_faq_has_a_fallback_without_creating_records(self):
        FAQ.objects.all().delete()
        response = self.client.get('/faqs_api/')
        self.assertEqual(response.json()['faqs'][0]['question'], 'No questions available')
        self.assertFalse(FAQ.objects.exists())
        FAQ.objects.create(question='What?', answer='A task.')
        self.assertEqual(self.client.get('/faqs_api/').json()['faqs'], [
            {'question': 'What?', 'answer': 'A task.'},
        ])


@override_settings(STORAGES=TEST_STORAGES)
class AccountTests(TestCase):
    def setUp(self):
        self.credentials = {'username': 'alex', 'password': 'A local test password 123'}
        self.user = User.objects.create_user(**self.credentials, email='alex@example.org')

    def test_login_recovers_missing_profile(self):
        UserProfile.objects.filter(user=self.user).delete()
        response = self.client.post('/login_api/', self.credentials)
        self.assertTrue(response.json()['success'])
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())

    def test_form_and_json_writes_use_the_page_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.get('/login/')
        login = client.post('/login_api/', self.credentials, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertTrue(login.json()['success'])
        client.get('/profile/')
        payload = {'title': 'Write from the task form'}
        self.assertEqual(client.post('/tasks/create/', payload, content_type='application/json').status_code, 403)
        response = client.post('/tasks/create/', payload, content_type='application/json',
                               HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 201)

    def test_login_profile_and_logout(self):
        self.assertFalse(self.client.get('/check_authenticated/').json()['is_authenticated'])
        self.assertEqual(self.client.get('/get_user_profile/').status_code, 403)
        response = self.client.post('/login_api/', self.credentials)
        self.assertTrue(response.json()['success'])
        self.assertTrue(self.client.get('/check_authenticated/').json()['is_authenticated'])
        self.assertEqual(self.client.get('/get_user_profile/').json()['username'], 'alex')
        self.assertTemplateUsed(self.client.get('/profile/'), 'profile.html')
        self.assertRedirects(self.client.get('/login/'), reverse('home'))
        self.assertTrue(self.client.post('/logout/').json()['success'])
        self.assertFalse(self.client.get('/check_authenticated/').json()['is_authenticated'])

    def test_registration_keeps_honeypot_and_auto_login(self):
        data = dict(self.credentials, username='jamie', email='jamie@example.org',
                    password_confirm=self.credentials['password'])
        self.assertEqual(self.client.post('/signup_api/', dict(data, gender='x')).status_code, 400)
        self.assertTrue(self.client.post('/signup_api/', data).json()['success'])
        self.assertEqual(self.client.get('/get_user_profile/').json()['username'], 'jamie')
        self.assertEqual(self.client.post('/signup_api/', data).status_code, 400)

    def test_password_link_is_usable_once(self):
        response = self.client.post('/forgot/', {'email': self.user.email},
                                    content_type='application/json', secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        link = urlsplit(mail.outbox[0].body.split()[-1])
        self.assertEqual((link.scheme, link.netloc), ('https', 'testserver'))
        self.assertTrue(link.path.startswith('/reset_pass_page/'))
        self.assertTemplateUsed(self.client.get(link.path), 'reset_pass.html')
        endpoint = link.path.replace('reset_pass_page', 'reset_pass_api')
        payload = {'new_password': 'My next password', 'confirm_password': 'My next password'}
        self.assertEqual(self.client.post(endpoint, payload, content_type='application/json').status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(payload['new_password']))
        self.assertEqual(self.client.post(endpoint, payload, content_type='application/json').status_code, 400)

    def test_recovery_bad_input_returns_json(self):
        for path in ('/forgot/', '/reset_pass_api/sample/token/'):
            for data in ('{', '[]', '{}', 'null'):
                with self.subTest(path=path, data=data):
                    response = self.client.post(path, data, content_type='application/json')
                    self.assertEqual(response.status_code, 400)
                    self.assertIn('error', response.json())
        self.assertEqual(len(mail.outbox), 0)


class TaskApiTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner')
        self.other = User.objects.create_user('other')
        self.client.force_login(self.owner)
        self.task = Task.objects.create(user=self.owner, title='Test task', description='details')
        self.base = reverse('task_detail', args=[self.task.pk])

    def test_list_filters_by_owner_category_and_status(self):
        Task.objects.create(user=self.other, title='Private')
        Task.objects.create(user=self.owner, title='Done', status='completed')
        Task.objects.create(user=self.owner, title='Learning', category='education', status='in_progress')
        tasks = self.client.get('/tasks/').json()['tasks']
        self.assertEqual([task['title'] for task in tasks], ['Learning', 'Test task'])
        by_category = self.client.get('/tasks/?category=work').json()['tasks']
        self.assertEqual([task['id'] for task in by_category], [self.task.pk])

    def test_task_lifecycle_and_response_shapes(self):
        response = self.client.post('/tasks/create/', {'title': 'Buy coffee'}, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.json()), {'id', 'title', 'category'})
        self.assertEqual(response.json()['category'], 'work')
        change = {'title': 'New title', 'description': 'Long description. ' * 10, 'status': 'completed'}
        response = self.client.put(self.base + 'update/', change, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {'id', 'title', 'status'})
        detail = self.client.get(self.base).json()['task']
        self.assertEqual(detail['description'], change['description'])
        self.assertIn('created_at', detail)
        self.assertNotIn(self.task.pk, [t['id'] for t in self.client.get('/tasks/').json()['tasks']])
        self.assertEqual(self.client.delete(self.base + 'delete/').status_code, 200)
        self.assertEqual(self.client.get(self.base).status_code, 404)

    def test_other_users_cannot_read_edit_or_delete_tasks(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.base).status_code, 404)
        response = self.client.put(self.base + 'update/', {'title': 'another'}, content_type='application/json')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.delete(self.base + 'delete/').status_code, 404)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, 'Test task')

    def test_mutation_methods_and_required_title(self):
        for path in ('/tasks/create/', self.base + 'update/', self.base + 'delete/'):
            self.assertEqual(self.client.get(path).status_code, 405)
        response = self.client.post('/tasks/create/', {}, content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_validation_keeps_invalid_tasks_out_of_the_list(self):
        for payload in (
            {'title': '   '}, {'title': 12}, {'title': 'a' * 256},
            {'title': 'New', 'category': 'unknown'}, {'title': 'New', 'category': []},
            {'title': 'New', 'description': {}},
        ):
            with self.subTest(payload=payload):
                response = self.client.post('/tasks/create/', payload, content_type='application/json')
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json())
        self.assertEqual(Task.objects.count(), 1)
        for payload in ({'status': 'lost'}, {'title': ''}, {'description': False}):
            with self.subTest(payload=payload):
                response = self.client.put(self.base + 'update/', payload, content_type='application/json')
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json())
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'pending')
        self.assertEqual(self.task.description, 'details')

    def test_partial_update_can_clear_a_description_and_cannot_change_owner(self):
        response = self.client.put(self.base + 'update/', {'description': '', 'user': self.other.pk},
                                   content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, 'Test task')
        self.assertEqual(self.task.description, '')
        self.assertEqual(self.task.user_id, self.owner.pk)

    def test_out_of_range_task_ids_are_missing(self):
        self.assertEqual(self.client.get('/tasks/999999999999999999999999/').status_code, 404)
