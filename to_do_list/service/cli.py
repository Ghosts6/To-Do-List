"""Manage tasks in the same local Django database used by the website."""

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

import django
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DatabaseError

from . import __version__


class CommandError(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise CommandError(f'{message}. Run "{self.prog} --help" for usage.', 2)


def task_id(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError('Task IDs must be positive integers.')
    return number


def parser():
    from .models import Task

    # Suppress defaults so a subcommand cannot reset flags supplied before it.
    common = Parser(add_help=False, argument_default=argparse.SUPPRESS, allow_abbrev=False)
    common.add_argument('--user', metavar='NAME', help='Django username (defaults to TODO_USER)')
    common.add_argument('--password-stdin', action='store_true', help='read one line from standard input')
    common.add_argument('--json', action='store_true', help='emit machine-readable output and errors')
    common.add_argument('--version', action='version', version=f'todo {__version__}')

    root = Parser(prog='todo', description=__doc__, parents=[common], allow_abbrev=False)
    commands = root.add_subparsers(dest='command', required=True, metavar='COMMAND')

    def command(name, help_text):
        return commands.add_parser(name, help=help_text, description=help_text,
                                   parents=[common], allow_abbrev=False)

    statuses = dict(Task.STATUS_CHOICES)
    listing = command('list', 'List active tasks, newest first.')
    listing.add_argument('-c', '--category', metavar="NAME")
    scope = listing.add_mutually_exclusive_group()
    scope.add_argument('--all', action='store_true', help='include completed tasks')
    scope.add_argument('-s', '--status', choices=statuses)

    show = command('show', 'Show one task, including its description and dates.')
    show.add_argument('id', type=task_id)

    add = command('add', 'Create a pending task.')
    add.add_argument('title')
    add.add_argument('-c', '--category', metavar="NAME", help='defaults to work')
    add.add_argument('-d', '--description')

    update = command('update', 'Change the supplied fields and keep the rest.')
    update.add_argument('id', type=task_id)
    update.add_argument('--title')
    update.add_argument('-d', '--description', help='pass an empty string to clear it')
    update.add_argument('-c', '--category', metavar='NAME')
    update.add_argument('-s', '--status', choices=statuses)

    complete = command('complete', 'Mark a task as completed.')
    complete.add_argument('id', type=task_id)

    delete = command('delete', 'Delete a task after confirmation.')
    delete.add_argument('id', type=task_id)
    delete.add_argument('-y', '--yes', action='store_true', help='confirm without a prompt')

    export = command('export', 'Export all tasks, including completed ones, to JSON.')
    export.add_argument('-c', '--category', metavar="NAME")
    export.add_argument('-s', '--status', choices=statuses)
    export.add_argument('-o', '--output', type=Path, help='create a new file instead of writing to stdout')
    category = command('category', 'Manage your categories by name or key.')
    actions = category.add_subparsers(dest='action', required=True)
    for action in ('list', 'add', 'rename', 'delete', 'move', 'sort', 'reset'):
        sub = actions.add_parser(action, parents=[common], allow_abbrev=False)
        if action in ('rename', 'delete', 'move'):
            sub.add_argument('key')
        if action in ('add', 'rename'):
            sub.add_argument('name')
        if action == 'move':
            sub.add_argument('position', type=int, help='One-based position')
        if action == 'sort':
            sub.add_argument('direction', choices=('az', 'za'))
    return root


def sign_in(args):
    from django.contrib.auth import authenticate

    if not args.user:
        raise CommandError('Specify --user NAME or set TODO_USER.', 2)

    database = settings.DATABASES['default']
    path = str(database['NAME'])
    if (database['ENGINE'] == 'django.db.backends.sqlite3'
            and not path.startswith(('file:', ':memory:')) and not Path(path).is_file()):
        raise CommandError('Database missing. Check TODO_DATABASE or run "python manage.py migrate".')

    if args.password_stdin:
        password = sys.stdin.readline().rstrip('\r\n')
    elif sys.stdin.isatty():
        password = getpass.getpass('ToDoList password: ')
    else:
        raise CommandError('Use --password-stdin to read a password in a script.', 2)
    if not password:
        raise CommandError('A password is required.', 3)
    user = authenticate(username=args.user, password=password)
    if user is None:
        raise CommandError('Invalid username or password.', 3)
    return user


def encode(data, *, pretty=False):
    return json.dumps(data, cls=DjangoJSONEncoder, ensure_ascii=False, indent=2 if pretty else None)


def export_file(path, data):
    def create_file(name, flags):
        return os.open(name, flags, 0o600)

    try:
        with open(path, 'x', encoding='utf-8', opener=create_file) as output:
            output.write(encode(data, pretty=True) + '\n')
    except FileExistsError as exc:
        raise CommandError(f'{path} already exists. Choose a new filename.') from exc
    return {'exported': len(data['tasks']), 'path': str(path)}


def execute(args):
    from . import tasks

    fields = {key: value for key, value in vars(args).items()
              if key in ('title', 'description', 'category', 'status') and value is not None}
    if args.command == 'update' and not fields:
        raise CommandError('Supply --title, --description, --category or --status to update a task.', 2)
    if args.command == 'delete' and not args.yes and (args.json or args.password_stdin or not sys.stdin.isatty()):
        raise CommandError('Deletion without a prompt requires --yes.', 2)

    user = sign_in(args)
    if args.command == 'category':
        from . import categories

        if args.action == 'list':
            return {'categories': categories.listing(user)}
        action = args.direction if args.action == 'sort' else args.action
        return {'categories': categories.change(
            user, action, getattr(args, 'key', ''), getattr(args, 'name', ''),
            getattr(args, 'position', None)
        )}
    if args.command in ('list', 'export'):
        exporting = args.command == 'export'
        result = {'tasks': tasks.list_tasks(user, category=args.category, status=args.status,
                                            include_completed=exporting or args.all, detailed=exporting)}
        if exporting and args.output and args.output != Path('-'):
            return export_file(args.output, result)
        return result
    if args.command == 'delete':
        if not args.yes:
            task = tasks.get_task(user, args.id)
            print(f'Delete task {task.id} {task.title!r}? [y/N] ', file=sys.stderr, end='', flush=True)
            if sys.stdin.readline().strip().lower() not in ('y', 'yes'):
                raise CommandError('Cancelled. No task was deleted.')
        tasks.delete_task(user, args.id)
        return {'deleted': args.id}
    if args.command == 'add':
        task = tasks.create_task(user, fields)
    elif args.command == 'show':
        task = tasks.get_task(user, args.id)
    else:
        if args.command == 'complete':
            fields = {'status': 'completed'}
        task = tasks.update_task(user, args.id, fields)
    return {'task': tasks.task_data(task, detailed=True)}


def display(args, result):
    if args.json:
        print(encode(result))
    elif 'categories' in result:
        for index, row in enumerate(result['categories'], 1):
            print(f"{index}. {row['label']} ({row['key']})")
    elif 'exported' in result:
        print(f"Exported {result['exported']} tasks to {result['path']}.")
    elif args.command == 'export':
        print(encode(result, pretty=True))
    elif args.command == 'delete':
        print(f"Deleted task {result['deleted']}.")
    else:
        rows = result['tasks'] if args.command == 'list' else [result['task']]
        if not rows:
            print('No matching tasks.')
        for task in rows:
            print(f"#{task['id']}  [{task['status']}]  {task['category']}  {task['title']}")
            if args.command == 'show':
                print(task['description'] or 'No description.')
                print(f"Created {task['created_at'].isoformat()}  Updated {task['updated_at'].isoformat()}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv

    def fail(message, code=1):
        error = encode({'error': message}) if '--json' in argv else f'todo: {message}'
        print(error, file=sys.stderr)
        return code

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'to_do_list.settings')
    try:
        django.setup()
        from .models import Task
        from .categories import InvalidCategory
        from .tasks import InvalidTask

        defaults = argparse.Namespace(user=os.environ.get('TODO_USER'), json=False, password_stdin=False)
        args = parser().parse_args(argv, namespace=defaults)
        try:
            display(args, execute(args))
        except Task.DoesNotExist:
            return fail('Task not found.', 4)
        except (InvalidTask, InvalidCategory) as exc:
            return fail(str(exc), 2)
    except CommandError as exc:
        return fail(str(exc), exc.code)
    except DatabaseError:
        return fail('Database error. Check TODO_DATABASE and run "python manage.py migrate" if needed.')
    except ImproperlyConfigured as exc:
        return fail(str(exc))
    except OSError as exc:
        return fail(str(exc))
    except (KeyboardInterrupt, EOFError):
        return fail('Cancelled.', 130)
    return 0


if __name__ == '__main__':
    sys.exit(main())
