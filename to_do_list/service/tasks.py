"""Task operations shared by the Django views and the local command line."""

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction

from . import categories
from .models import Task


class InvalidTask(ValueError):
    """A task field failed validation."""


def _validate(data):
    for key, value in data.items():
        if key == 'description' and value is None:
            continue
        if key == 'title' and (not isinstance(value, str) or not value.strip()):
            raise InvalidTask('Title is required')
        if not isinstance(value, str):
            raise InvalidTask(f'{key.capitalize()} must be text.')
        try:
            Task._meta.get_field(key).clean(value, None)
        except ValidationError as exc:
            raise InvalidTask(f'Invalid {key}. {exc.messages[0]}') from exc


def validate_category(user, fields):
    if 'category' in fields:
        User.objects.select_for_update().get(pk=user.pk)
        fields['category'] = categories.resolve(user, fields['category'])


@transaction.atomic
def create_task(user, data):
    fields = {'title': data.get('title'), 'description': data.get('description')}
    if 'category' in data:
        fields['category'] = data['category']
    validate_category(user, fields)
    _validate(fields)
    return Task.objects.create(user=user, **fields)


def get_task(user, task_id):
    try:
        return Task.objects.get(user=user, pk=task_id)
    except OverflowError as exc:
        raise Task.DoesNotExist from exc


@transaction.atomic
def update_task(user, task_id, data):
    task = get_task(user, task_id)
    changes = {key: data[key] for key in ('title', 'description', 'status', 'category') if key in data}
    validate_category(user, changes)
    _validate(changes)
    if changes:
        for key, value in changes.items():
            setattr(task, key, value)
        task.save(update_fields=[*changes, 'updated_at'])
    return task


def delete_task(user, task_id):
    get_task(user, task_id).delete()


def task_data(task, *, detailed=False):
    data = {
        'id': task.id,
        'title': task.title,
        'description': task.description,
        'status': task.status,
        'category': task.category,
    }
    if detailed:
        data.update(created_at=task.created_at, updated_at=task.updated_at)
    return data


def list_tasks(user, *, category=None, status=None, include_completed=False, detailed=False):
    tasks = Task.objects.filter(user=user)
    if category:
        tasks = tasks.filter(category=categories.resolve(user, category))
    if status:
        tasks = tasks.filter(status=status)
    elif not include_completed:
        tasks = tasks.filter(status__in=('pending', 'in_progress'))
    return [task_data(task, detailed=detailed) for task in tasks.order_by('-created_at', '-pk')]
