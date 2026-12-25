from django.contrib.auth.models import User
from django.test import TestCase

from . import categories, tasks


class CategoryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner')
        self.other = User.objects.create_user('other')
        self.client.force_login(self.owner)

    def test_profile_and_task_ownership(self):
        response = self.client.post('/categories/', {'action': 'add', 'name': 'Travel'})
        self.assertRedirects(response, '/profile/#categories')
        key = categories.listing(self.owner)[-1]['key']
        self.assertContains(self.client.get('/'), 'Travel')
        self.assertContains(self.client.get('/profile/'), 'Travel')
        task = tasks.create_task(self.owner, {'title': 'Tickets', 'category': key})
        with self.assertRaises(categories.InvalidCategory):
            tasks.create_task(self.other, {'title': 'Private', 'category': key})
        self.assertEqual(self.client.post('/categories/', {'action': 'add', 'name': ' travel '}).status_code, 400)
        categories.change(self.owner, 'rename', key, 'Trips')
        self.assertEqual(tasks.list_tasks(self.owner, category='Trips')[0]['id'], task.pk)
        tasks.update_task(self.owner, task.pk, {'status': 'completed'})
        with self.assertRaises(categories.InvalidCategory):
            categories.change(self.owner, 'delete', key)
        tasks.update_task(self.owner, task.pk, {'category': 'work'})
        categories.change(self.owner, 'delete', key)
        self.assertEqual(categories.listing(self.owner), categories.listing(self.other))

    def test_order_and_defaults(self):
        rows = categories.change(self.owner, 'move', 'work', position=3)
        self.assertEqual(rows[2]['key'], 'work')
        self.assertEqual(categories.change(self.owner, 'az')[0]['key'], 'customer_support')
        self.assertEqual(categories.change(self.owner, 'za')[0]['key'], 'work')
        self.assertEqual(categories.change(self.owner, 'reset'), categories.listing(self.other))
        with self.assertRaises(categories.InvalidCategory):
            categories.change(self.owner, 'delete', 'work')
