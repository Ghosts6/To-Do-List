"""Optional end-to-end tests. Run with manage.py test service.browser_tests."""

import os

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core import mail
from django.test import RequestFactory, override_settings
from playwright.sync_api import expect, sync_playwright

from to_do_list.views import custom_server_error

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
        engine = getattr(playwright, os.environ.get('PLAYWRIGHT_BROWSER', 'chromium'))
        browser = engine.launch(channel=os.environ.get('PLAYWRIGHT_CHANNEL'))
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
        page.fill('.task-editor textarea', '')
        page.click('.confirm-task')
        self.accept_alert()
        page.reload()
        page.click('#tab-personal')
        page.click('#personal .toggle-desc')
        expect(page.locator('#personal .task-desc-full')).to_have_text('No description.')
        page.click('#personal .edit-task')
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
        question = page.get_by_role('button', name='Where are tasks?')
        question.press('Enter')
        expect(page.get_by_text('In your profile.', exact=True)).to_be_visible()
        page.fill('#faq-search', 'nothing matches')
        expect(page.locator('.faq-empty')).to_be_visible()
        page.click('.faq-empty button')
        expect(question).to_be_visible()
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

    def test_profile_recovers_after_an_interrupted_read(self):
        page = self.page
        page.route('**/tasks/', lambda route: route.abort(), times=1)
        self.visit('/profile/')
        self.sign_in(self.password)
        expect(page.locator('.summary')).to_have_attribute('aria-busy', 'false')
        page.click('#work .retry')
        expect(page.locator('#count-active')).to_have_text('1')
        for _ in range(5):
            page.reload()
            expect(page.locator('.task-title')).to_have_text('Plan <review> & notes')

    def test_slow_first_load_does_not_hide_a_new_task(self):
        page = self.page
        page.add_init_script("""{
            const request = window.fetch;
            window.fetch = async (...args) => {
                const response = await request(...args);
                if (args[0] === '/tasks/' && !window.releaseList) {
                    const snapshot = await response.json();
                    return { ok: true, json: () => new Promise(resolve => {
                        window.releaseList = () => resolve(snapshot);
                    }) };
                }
                return response;
            };
        }""")
        self.visit('/profile/')
        self.sign_in(self.password)
        page.wait_for_function('!!window.releaseList')
        page.click('#tab-create_task')
        page.fill('#create-task-form [name=title]', 'Added while loading')
        page.select_option('#create-task-form select', 'work')
        page.fill('#create-task-form textarea', 'Keep this visible')
        page.click('.submit')
        self.accept_alert()
        expect(page.locator('#count-active')).to_have_text('2')
        page.evaluate('window.releaseList()')
        expect(page.locator('.task-title').first).to_have_text('Added while loading')
        expect(page.locator('#count-active')).to_have_text('2')

    def test_error_countdown_retry_and_cancel(self):
        page = self.page
        response = custom_server_error(RequestFactory().get('/test-error/'))
        self.assertEqual(response.status_code, 500)
        page.route('**/test-error/', lambda route: route.fulfill(
            status=500, content_type='text/html', body=response.content,
        ))
        page.clock.install()
        self.visit('/test-error/')
        page.clock.fast_forward(61000)
        page.click('#cancel-redirect')
        expect(page.locator('#home-link')).to_be_focused()
        page.clock.fast_forward(120000)
        expect(page).to_have_url(self.live_server_url + '/test-error/')
        with page.expect_response('**/test-error/'):
            page.click('#retry-page')
        page.wait_for_load_state('load')
        page.clock.fast_forward(121000)
        page.wait_for_url(self.live_server_url + '/home/')

    def test_phone_demo_and_start_with_keyboard(self):
        page = self.page
        page.set_viewport_size({'width': 320, 'height': 650})
        self.visit('/home/')
        offsets = page.locator('.image-text').evaluate("""screen => {
            const middle = screen.getBoundingClientRect();
            const transform = getComputedStyle(screen.closest('.card')).transform;
            const inverse = new DOMMatrix(transform).inverse();
            return ['.card-image', '.text', '.hidden', '.preview-label'].map(selector => {
                const rect = screen.querySelector(selector).getBoundingClientRect();
                return new DOMPoint(rect.x + rect.width / 2 - middle.x - middle.width / 2,
                    rect.y + rect.height / 2 - middle.y - middle.height / 2).matrixTransform(inverse).x;
            });
        }""")
        self.assertTrue(all(abs(offset) < 0.5 for offset in offsets))
        requests = []
        page.on('request', lambda req: requests.append(req.url))
        demo = page.locator('#phone-demo')
        page.locator('.image-text').press('Enter')
        expect(demo).to_be_visible()
        expect(page.locator('.demo-back')).to_be_focused()
        for count, checkbox in enumerate(demo.locator('input').all(), 1):
            checkbox.press('Space')
            expect(demo.locator('output')).to_have_text(f'{count} of 3 done')
        self.assertFalse(any('/tasks/' in url for url in requests))
        page.keyboard.press('Escape')
        expect(demo).not_to_be_visible()
        expect(page.locator('.image-text')).to_be_focused()
        page.keyboard.press('ArrowRight')
        expect(page.locator('.start-btn')).to_be_focused()
        page.keyboard.press('ArrowLeft')
        expect(page.locator('.image-text')).to_be_focused()
        page.locator('.start-btn').press('Enter')
        expect(page.locator('#task [name=title]')).to_be_focused()

    def test_phone_static_fallback(self):
        page = self.page
        page.set_viewport_size({'width': 1280, 'height': 800})
        requests = []
        page.on('request', lambda req: requests.append(req.url))
        page.add_init_script("""{
            const mode = location.search;
            if (mode === '?limited') Object.defineProperty(navigator, 'hardwareConcurrency', {value: 2});
            if (mode === '?unsupported') Object.defineProperty(window, 'WebGL2RenderingContext', {value: undefined});
            if (mode === '?paused') localStorage.setItem('todo.pauseMotion', 'true');
        }""")
        for state in ('reduce', 'limited', 'unsupported', 'paused'):
            with self.subTest(state=state):
                page.goto('about:blank')
                page.emulate_media(reduced_motion='reduce' if state == 'reduce' else 'no-preference')
                self.visit('/home/?' + state)
                page.wait_for_load_state('networkidle')
                expect(page.locator('.checklist-static')).to_be_visible()
                expect(page.locator('.checklist-art canvas')).to_have_count(0)
                self.assertFalse(any('three.min' in url or 'checklist.mjs' in url for url in requests))

    def test_checklist_visibility_motion_and_context_loss(self):
        page = self.page
        page.set_viewport_size({'width': 1280, 'height': 800})
        if not page.evaluate("""() => !!document.createElement('canvas').getContext('webgl2', {
            alpha: true, antialias: true, failIfMajorPerformanceCaveat: true, powerPreference: 'low-power'
        })"""):
            self.skipTest('Hardware WebGL 2 is unavailable')
        page.emulate_media(reduced_motion='no-preference')
        self.visit('/home/')
        self.assertFalse(page.evaluate('Todo.motion.matches'))
        if not page.evaluate('Todo.canAnimate()'):
            self.skipTest('This browser reports a low-power device')
        canvas = page.locator('.checklist-art canvas')
        expect(canvas).to_be_visible()
        self.assertTrue(canvas.evaluate('c => c.width <= Math.ceil(c.clientWidth * 1.5)'))
        page.mouse.move(850, 350)
        page.evaluate("""() => {
            Object.defineProperty(document, 'hidden', {value: true, configurable: true});
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        expect(canvas).not_to_be_visible()
        page.evaluate("""() => {
            delete document.hidden;
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        expect(canvas).to_be_visible()
        page.emulate_media(reduced_motion='reduce')
        expect(page.locator('.checklist-static')).to_be_visible()
        expect(canvas).not_to_be_visible()
        page.emulate_media(reduced_motion='no-preference')
        expect(canvas).to_be_visible()
        canvas.dispatch_event('webglcontextlost')
        expect(canvas).to_have_count(0)
        expect(page.locator('.checklist-static')).to_be_visible()

    def test_manage_categories(self):
        page = self.page
        self.visit('/profile/')
        self.sign_in(self.password)
        page.click('#manage-categories')
        page.fill('#categories [placeholder="New category"]', 'Travel')
        page.click('#categories [value=add]')
        page.click('#categories [value=az]')
        page.click('#close-categories')
        page.click('#tab-work')
        page.click('.edit-task')
        page.select_option('.task-editor [name=category]', label='Travel')
        page.click('.confirm-task')
        self.accept_alert()
        expect(page.locator('.panel.active h2')).to_have_text('Travel')
        page.click('#manage-categories')
        page.click('#categories [value=delete]')
        expect(page.locator('#categories [role=alert]')).to_contain_text('Move all tasks')
