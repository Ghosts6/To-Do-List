"""Optional end-to-end tests. Run with manage.py test service.browser_tests."""

import os

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core import mail
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from .models import FAQ, Task
from .tests import TEST_STORAGES


@override_settings(
    STORAGES=TEST_STORAGES,
    PUBLIC_BASE_URL='',
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class BrowserTests(StaticLiveServerTestCase):
    def setUp(self):
        self.password = 'Some example words 123'
        self.user = User.objects.create_user('alex', 'alex@example.org', self.password)
        self.description = 'A full description with more than fifty characters. ' * 4 + 'End.'
        Task.objects.create(user=self.user, title='Plan <review> & notes', description=self.description)
        FAQ.objects.create(question='Where are tasks?', answer='In your profile.')
        self.errors = []
        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        browser = playwright.chromium.launch(channel=os.environ.get('PLAYWRIGHT_CHANNEL'))
        self.addCleanup(browser.close)
        self.page = browser.new_page(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
        self.page.set_default_timeout(6000)
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def visit(self, path):
        self.page.goto(self.live_server_url + path)

    def accept_alert(self):
        self.page.locator('.swal2-confirm').click()
        expect(self.page.locator('.swal2-container')).to_have_count(0)

    def sign_in(self, password):
        self.page.fill('#loginForm [name=username]', self.user.username)
        self.page.fill('#loginPassword', password)
        self.page.click('#L-btn')
        self.page.wait_for_url(self.live_server_url + '/profile/')

    def test_task_editing_and_deletion(self):
        page = self.page
        self.visit('/profile/')
        self.sign_in(self.password)
        expect(page.locator('.task-title')).to_have_text('Plan <review> & notes')
        page.click('.toggle-desc')
        page.click('.edit-task')
        expect(page.locator('.task-editor textarea')).to_have_value(self.description)
        page.fill('.task-editor [name=title]', 'Not saved')
        page.click('.discard-task')
        expect(page.locator('.task-title')).to_have_text('Plan <review> & notes')

        page.click('.edit-task')
        page.fill('.task-editor textarea', self.description + ' Updated.')
        page.select_option('.edit-select', 'in_progress')
        page.click('.confirm-task')
        self.accept_alert()
        expect(page.locator('#count-progress')).to_have_text('1')
        expect(page.locator('.task-desc-full')).to_have_text(self.description + ' Updated.')
        page.reload()
        page.click('.toggle-desc')
        expect(page.locator('.task-desc-full')).to_have_text(self.description + ' Updated.')

        page.click('.delete-task')
        page.click('.swal2-cancel')
        expect(page.locator('.task-item')).to_have_count(1)
        page.click('.delete-task')
        self.accept_alert()
        expect(page.locator('#work .task-empty')).to_be_visible()
        expect(page.locator('#count-active')).to_have_text('0')
        page.click('#tab-personal')
        page.click('#personal .add-here')
        expect(page.locator('#create-task-form select')).to_have_value('personal')
        page.fill('#create-task-form [name=title]', 'Next task')
        page.fill('#create-task-form textarea', 'Next description')
        page.click('.submit')
        self.accept_alert()
        expect(page.locator('#personal .task-title')).to_have_text('Next task')
        page.click('.edit-task')
        page.select_option('.edit-select', 'completed')
        page.click('.confirm-task')
        self.accept_alert()
        expect(page.locator('#personal .task-empty')).to_be_visible()
        expect(page.locator('#count-active')).to_have_text('0')

    def test_guest_draft_signup_and_logout(self):
        page = self.page
        self.visit('/')
        page.click('.start-btn')
        page.fill('#task [name=title]', 'Get started')
        page.select_option('#task select', 'education')
        page.fill('#task textarea', 'Draft to keep')
        page.click('.submit')
        page.click('#signUp')
        page.fill('#signUpForm [name=username]', 'jamie')
        page.fill('#signUpForm [name=email]', 'jamie@example.org')
        page.fill('#passwordSignup', self.password)
        page.click('#S-lock')
        expect(page.locator('#passwordSignup')).to_have_attribute('type', 'text')
        page.click('#S-lock')
        page.fill('#confirmPasswordSignup', self.password)
        page.click('#S-btn')
        page.wait_for_url(self.live_server_url + '/home/#task')
        expect(page.locator('#task textarea')).to_have_value('Draft to keep')
        expect(page.locator('#task select')).to_have_value('education')
        page.click('.submit')
        self.accept_alert()
        self.visit('/profile/')
        page.click('#tab-education')
        expect(page.locator('.task-title')).to_have_text('Get started')
        page.click('#logout-button')
        page.wait_for_url(self.live_server_url + '/home/')
        expect(page.locator('#login-button')).to_be_visible()

    def test_password_recovery_and_login(self):
        page = self.page
        page.set_viewport_size({'width': 1280, 'height': 800})
        self.visit('/login/')
        page.click('#signUp')
        expect(page.locator('#signUpForm')).to_be_visible()
        page.click('#signIn')
        page.click('a[href="/forgot/"]')
        page.fill('#email', self.user.email)
        page.click('#submit')
        self.accept_alert()
        self.assertEqual(len(mail.outbox), 1)
        page.goto(mail.outbox[0].body.split()[-1])
        changed = 'A different password 42'
        page.fill('#new-password', changed)
        page.click('#N-lock')
        expect(page.locator('#new-password')).to_have_attribute('type', 'text')
        page.fill('#confirm-password', changed)
        page.click('#submit-btn')
        self.accept_alert()
        page.wait_for_url(self.live_server_url + '/login/')
        self.visit('/profile/')
        self.sign_in(changed)

    def test_public_pages_and_keyboard_navigation(self):
        page = self.page
        self.visit('/')
        page.click('.menu-toggle')
        expect(page.locator('#site-nav')).to_be_visible()
        page.keyboard.press('Escape')
        expect(page.locator('.menu-toggle')).to_be_focused()
        page.click('.menu-toggle')
        page.click('#site-nav a[href="/faqs/"]')
        page.locator('.question').press('Enter')
        expect(page.locator('.answer')).to_be_visible()
        page.fill('#faq-search', 'nothing matches')
        expect(page.locator('.faq-empty')).to_be_visible()
        page.click('.faq-empty button')
        expect(page.locator('.question')).to_be_visible()
        self.visit('/about_app/')
        page.locator('.diagram').first.click()
        expect(page.locator('dialog')).to_be_visible()
        page.keyboard.press('Escape')
        expect(page.locator('dialog')).not_to_be_visible()
        page.click('#scrollToTopButton')
        expect(page.locator('.top-bar .logo-title')).to_be_focused()

    def test_public_layout_and_reduced_motion(self):
        page = self.page
        for path in ('/', '/faqs/', '/about_app/', '/login/', '/forgot/',
                     '/reset_pass_page/example/token/', '/unknown-page/'):
            self.visit(path)
            page.evaluate('document.fonts.ready')
            for width in (320, 390, 768, 1024, 1440):
                with self.subTest(path=path, width=width):
                    page.set_viewport_size({'width': width, 'height': 844})
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    expect(page.locator('canvas')).to_have_count(0)
