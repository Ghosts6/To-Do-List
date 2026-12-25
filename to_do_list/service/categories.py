"""Per-user ordering and custom labels for stable task category keys."""

from uuid import uuid4

from django.contrib.auth.models import User
from django.db import transaction

from .models import CategoryPreferences, Task

DEFAULTS = dict(Task.CATEGORY_CHOICES)


class InvalidCategory(ValueError):
    pass


def preferences(user):
    if user.is_authenticated:
        return CategoryPreferences.objects.filter(user=user).first()
    return None


def listing(user, settings=None):
    settings = settings or preferences(user)
    labels = {**DEFAULTS, **(settings.custom if settings else {})}
    order = dict.fromkeys([*(settings.order if settings else []), *labels])
    return [
        {'key': key, 'label': labels[key], 'custom': key not in DEFAULTS}
        for key in order if key in labels
    ]


def resolve(user, value):
    if not isinstance(value, str):
        raise InvalidCategory('Choose a valid category.')
    rows = listing(user)
    for row in rows:
        if row['key'] == value:
            return value
    for row in rows:
        if row['label'].casefold() == value.strip().casefold():
            return row['key']
    raise InvalidCategory('Unknown category. Check your category list.')


@transaction.atomic
def change(user, action, key='', name='', position=None):
    User.objects.select_for_update().get(pk=user.pk)
    settings, _ = CategoryPreferences.objects.get_or_create(user=user)
    rows = listing(user, settings)
    order = [row['key'] for row in rows]
    if action in ('rename', 'delete', 'move'):
        key = resolve(user, key)
        if action != 'move' and key in DEFAULTS:
            raise InvalidCategory('Default categories can only be reordered.')
    if action in ('add', 'rename'):
        name = ' '.join(name.split())
        if not name or len(name) > 50 or not name.isprintable():
            raise InvalidCategory('Enter a category name of 1 to 50 characters.')
        if any((action == 'add' or row['key'] != key) and name.casefold() in (
            row['label'].casefold(), row['key'].casefold()
        ) for row in rows):
            raise InvalidCategory('That category already exists.')
        if action == 'add':
            key = 'custom_' + uuid4().hex
            order.append(key)
        settings.custom[key] = name
    elif action == 'delete':
        if Task.objects.filter(user=user, category=key).exists():
            raise InvalidCategory('Move all tasks, including completed tasks, before deleting this category.')
        del settings.custom[key]
        order.remove(key)
    elif action == 'move':
        if position == 'up':
            position = order.index(key)
        elif position == 'down':
            position = order.index(key) + 2
        if not isinstance(position, int) or not 1 <= position <= len(order):
            raise InvalidCategory(f'Choose a position from 1 to {len(order)}.')
        order.remove(key)
        order.insert(position - 1, key)
    elif action in ('az', 'za'):
        order = [row['key'] for row in sorted(
            rows, key=lambda row: row['label'].casefold(), reverse=action == 'za'
        )]
    elif action == 'reset':
        order = [*DEFAULTS, *settings.custom]
    else:
        raise InvalidCategory('Unknown category action.')
    settings.order = order
    settings.save()
    return listing(user, settings)
