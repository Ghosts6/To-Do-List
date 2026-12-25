"""Seed the public help page once and leave later admin edits intact."""

from django.db import migrations

QUESTIONS = (
    (
        'How do I create a new task?',
        (
            'Choose Create a task on Home or Create Task in Profile. Enter a title, choose a category, '
            'add a description and select Create Task. New tasks start as Pending.'
        ),
    ),
    (
        'How do I reset my password?',
        (
            'Choose Forgot your password? on the login page. Enter your account email and open the link '
            'in the message. Set a new password and use it to log in.'
        ),
    ),
    (
        'What should I do if I can’t log in?',
        'Use your username to log in. Check spelling and Caps Lock, then request a password reset if needed.',
    ),
    (
        'What technologies are used for the backend?',
        (
            'Django handles login, task management and the JSON endpoints. The project stores data in '
            'SQLite and accesses it through the Django ORM.'
        ),
    ),
    (
        'What technologies are used for the frontend?',
        (
            'Django templates, CSS and JavaScript power the interface. The background uses particles.js, '
            'the 3D checklist uses Three.js and SweetAlert2 shows confirmations.'
        ),
    ),
    (
        'Can I try the app without an account?',
        (
            'Choose Try demo on the left phone on Home. Check off the sample tasks to see your progress. '
            'The demo resets when you reload and never changes your own tasks.'
        ),
    ),
    (
        'Will I lose my draft when I sign in?',
        (
            'If you fill out the Home form as a guest and select Create Task, the page keeps a draft in '
            'this tab when browser storage is available. After you log in or sign up, review the draft '
            'and select Create Task again to save it.'
        ),
    ),
    (
        'Which task categories can I use?',
        (
            'Choose Work, Personal, Education, Management, Marketing & Sales or Customer Support. '
            'In Profile, select a category to see its active tasks.'
        ),
    ),
    (
        'What do Pending and In Progress mean?',
        (
            'Pending is for tasks you haven’t started. Choose In Progress when you begin working on one. '
            'Both statuses count toward the Active tasks total in Profile.'
        ),
    ),
    (
        'How do I read the full description or edit a task?',
        (
            'In Profile, open the task’s category. Select the chevron to expand the description. '
            'Use the pencil to change the title, description or status. Choose Save to keep your changes '
            'or Discard to leave the task as it was.'
        ),
    ),
    (
        'Where do completed tasks go?',
        (
            'Setting a task to Completed removes it from the active list and totals. It stays in your '
            'account. The terminal tool can list completed tasks and change their status back to Pending.'
        ),
    ),
    (
        'Can I undo a deletion?',
        (
            'Choose Cancel in the confirmation window to keep your task. Once you confirm deletion, '
            'there’s no undo. Choose Completed if you want to keep a record of finished work.'
        ),
    ),
    (
        'Why haven’t I received a password reset email?',
        (
            'Check the email address you used at signup and look in your spam folder. Reset links expire '
            'after one hour. If the link has expired, request another one.'
        ),
    ),
    (
        'How do I pause the background and 3D effects?',
        (
            'Choose Pause motion in the footer. Choose Resume motion to turn the effects back on. '
            'When your device requests reduced motion or data saving, the app uses a static illustration automatically.'
        ),
    ),
    (
        'How do I move between categories with a keyboard?',
        (
            'Press Tab to reach the category list, then use the arrow keys to move between categories. '
            'Home goes to the first category and End goes to Create Task.'
        ),
    ),
    (
        'Can I manage my tasks from the terminal?',
        (
            'Yes. Install the todo command on a computer with access to the same local database. '
            'Sign in with your ToDoList account to list, add, edit, complete or delete tasks. '
            'The project README includes setup instructions and examples.'
        ),
    ),
    (
        'How can I export my tasks?',
        (
            'Run todo export in the terminal to get a JSON copy of your tasks, including completed ones. '
            'You can save the result to a file. Exporting leaves your tasks in place.'
        ),
    ),
)

# Only replace text that still matches the answers shipped with the project.
ORIGINAL = {
    'How do I create a new task?': (
        'Log in, go to the tasks section, and click "Add Task." Fill in the required details and save to create the task.'
    ),
    'What technologies are used for the backend?': (
        'The backend is built using Django with Django ORM and Django REST Framework (DRF), '
        'and uses PostgreSQL as the database.'
    ),
    'What technologies are used for the frontend?': (
        'The frontend uses HTML, CSS, and JavaScript, with libraries like Particle.js for effects '
        'and SweetAlert2 for better alerts.'
    ),
}


def seed_questions(apps, schema_editor):
    faqs = apps.get_model('service', 'FAQ').objects.using(schema_editor.connection.alias)
    existing = {question.strip().casefold() for question in faqs.values_list('question', flat=True)}
    for question, answer in QUESTIONS:
        if question.casefold() not in existing:
            faqs.create(question=question, answer=answer)
        elif question in ORIGINAL:
            faqs.filter(question=question, answer=ORIGINAL[question]).update(answer=answer)


class Migration(migrations.Migration):
    dependencies = (('service', '0003_task_category'),)

    # Rolling back the code must never delete help content maintained in admin.
    operations = (migrations.RunPython(seed_questions, migrations.RunPython.noop),)
