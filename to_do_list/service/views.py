import json

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import (
    url_has_allowed_host_and_scheme,
    urlsafe_base64_decode,
    urlsafe_base64_encode,
)

from django.views.decorators.http import require_POST

from service import categories, tasks
from service.models import FAQ, Task, UserProfile


def json_body(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def task_page_context(user):
    icons = {
        'work': 'briefcase',
        'personal': 'user',
        'education': 'graduation-cap',
        'management': 'list-check',
        'marketing_sales': 'chart-line',
        'customer_support': 'headset',
    }
    return {
        'categories': [
            {**row, 'icon': icons.get(row['key'], 'folder')}
            for row in categories.listing(user)
        ],
        'statuses': Task.STATUS_CHOICES,
    }


def home(request):
    return render(request, 'home.html', task_page_context(request.user))


def about_app(request):
    return render(request, 'about_app.html')


@login_required
def profile(request):
    return render(request, 'profile.html', task_page_context(request.user))


@login_required
def create_task(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST requests are allowed'}, status=405)
    data = json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON data.'}, status=400)
    try:
        task = tasks.create_task(request.user, data)
    except (tasks.InvalidTask, categories.InvalidCategory) as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse({'id': task.id, 'title': task.title, 'category': task.category}, status=201)


@login_required
def update_task(request, task_id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'Only PUT requests are allowed'}, status=405)
    data = json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON data.'}, status=400)
    try:
        task = tasks.update_task(request.user, task_id, data)
    except Task.DoesNotExist:
        return JsonResponse({'error': 'Task not found'}, status=404)
    except (tasks.InvalidTask, categories.InvalidCategory) as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse({'id': task.id, 'title': task.title, 'status': task.status})


@login_required
def delete_task(request, task_id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Only DELETE requests are allowed'}, status=405)
    try:
        tasks.delete_task(request.user, task_id)
    except Task.DoesNotExist:
        return JsonResponse({'error': 'Task not found'}, status=404)
    return JsonResponse({'message': 'Task deleted successfully'})


@login_required
def list_tasks(request):
    try:
        task_list = tasks.list_tasks(request.user, category=request.GET.get('category'))
    except categories.InvalidCategory as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse({'tasks': task_list})


@login_required
def task_detail(request, task_id):
    try:
        task = tasks.get_task(request.user, task_id)
    except Task.DoesNotExist:
        return JsonResponse({'error': 'Task not found'}, status=404)
    return JsonResponse({'task': tasks.task_data(task, detailed=True)})



def login_signin(request):
    next_url = request.GET.get('next', '')
    if not next_url.startswith('/') or not url_has_allowed_host_and_scheme(next_url, allowed_hosts=set()):
        next_url = reverse('home')
    if request.user.is_authenticated:
        return redirect('home')
    return render(request, 'login.html', {'next_url': next_url})


def login_api(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        gender = request.POST.get('gender')

        if gender:
            return JsonResponse({'success': False, 'message': 'Bot detected'}, status=400)

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return JsonResponse({'success': True, 'message': 'Login successful'}, status=200)
        else:
            return JsonResponse({'success': False, 'message': 'Invalid username or password'}, status=400)

    return JsonResponse({'error': 'Only POST requests are allowed'}, status=405)


def signup_api(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')
        gender = request.POST.get('gender')

        if gender:
            return JsonResponse({'success': False, 'message': 'Bot detected'}, status=400)

        if not username or not email or not password or not password_confirm:
            return JsonResponse({'success': False, 'message': 'Fill in all the required fields'}, status=400)

        try:
            validate_email(email)
        except ValidationError:
            return JsonResponse({'success': False, 'message': 'Please enter a valid email address.'}, status=400)

        if password != password_confirm:
            return JsonResponse({'success': False, 'message': 'Passwords do not match'}, status=400)

        if User.objects.filter(username=username).exists():
            return JsonResponse({'success': False, 'message': 'Username already exists'}, status=400)

        if User.objects.filter(email__iexact=email).exists():
            return JsonResponse({'success': False, 'message': 'Email already exists'}, status=400)

        try:
            with transaction.atomic():
                User.objects.create_user(username=username, email=email, password=password)
        except IntegrityError:
            return JsonResponse({'success': False, 'message': 'Username already exists'}, status=400)

        user = authenticate(request, username=username, password=password)
        if user is None:
            return JsonResponse({'success': False, 'message': 'Authentication failed after signup'}, status=400)
        login(request, user)
        return JsonResponse({'success': True, 'message': 'User registered and logged in successfully'})

    return JsonResponse({'error': 'Only POST requests are allowed'}, status=405)


def forgot(request):
    if request.method != 'POST':
        return render(request, 'forgot.html')

    data = json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON data.'}, status=400)
    email = data.get('email')
    if not isinstance(email, str) or not email.strip():
        return JsonResponse({'error': 'Email is required.'}, status=400)

    user = User.objects.filter(email__iexact=email.strip(), is_active=True).first()
    if not user:
        return JsonResponse({'error': 'No user found with that email address.'}, status=400)

    path = reverse('reset_pass_page', kwargs={
        'uidb64': urlsafe_base64_encode(force_bytes(user.pk)),
        'token': default_token_generator.make_token(user),
    })
    reset_link = settings.PUBLIC_BASE_URL + path if settings.PUBLIC_BASE_URL else request.build_absolute_uri(path)
    try:
        send_mail(
            'Password Reset Request',
            f'Click the following link to reset your password: {reset_link}',
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
        )
    except OSError:
        return JsonResponse({'error': 'Email delivery is unavailable. Please try again later.'}, status=503)
    return JsonResponse({'message': 'Password reset email sent successfully.'})


def reset_pass_api(request, uidb64, token):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    data = json_body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid JSON data.'}, status=400)
    new_password = data.get('new_password')
    if new_password != data.get('confirm_password'):
        return JsonResponse({'error': 'Passwords do not match'}, status=400)
    if not isinstance(new_password, str) or not 8 <= len(new_password) <= 40:
        return JsonResponse({'error': 'Password length should be between 8 and 40 characters'}, status=400)

    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=uid, is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return JsonResponse({'error': 'Invalid user'}, status=400)

    if not default_token_generator.check_token(user, token):
        return JsonResponse({'error': 'Invalid or expired token'}, status=400)

    user.set_password(new_password)
    user.save(update_fields=['password'])
    return JsonResponse({'message': 'Password changed successfully'})


def reset_pass_page(request, uidb64, token):
    return render(request, 'reset_pass.html', {'uidb64': uidb64, 'token': token})


# User interaction apis

def check_authenticated(request):
    if request.user.is_authenticated:
        return JsonResponse({'is_authenticated': True})
    else:
        return JsonResponse({'is_authenticated': False})

def get_user_profile(request):
    if request.user.is_authenticated:
        try:
            profile = UserProfile.objects.get(user=request.user)
            username = profile.name if profile.name else request.user.username
        except UserProfile.DoesNotExist:
            username = request.user.username
        return JsonResponse({'username': username})
    else:
        return JsonResponse({'error': 'User not authenticated'}, status=403)

def logout_view(request):
    if request.method == "POST":
        logout(request)
        return JsonResponse({'success': True})
    return JsonResponse({'error': 'Invalid request'}, status=400)

# Rest of apis

def faqs_api(request):
    faqs = list(FAQ.objects.order_by('id').values('question', 'answer'))
    if not faqs:
        faqs = [{
            'question': 'No questions available',
            'answer': 'There are no records available at this time.',
        }]
    return JsonResponse({'faqs': faqs})


def faqs(request):
    return render(request, 'faqs.html')


@login_required
@require_POST
def manage_categories(request):
    data = request.POST
    try:
        categories.change(request.user, data.get('action'), data.get('key', ''),
                          data.get('name', ''), data.get('position', request.GET.get('position')))
    except categories.InvalidCategory as exc:
        context = task_page_context(request.user)
        context['category_error'] = str(exc)
        return render(request, 'profile.html', context, status=400)
    return redirect(reverse('profile') + '#categories')
