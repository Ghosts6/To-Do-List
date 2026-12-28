![ToDoList banner](https://github.com/Ghosts6/Local-website/blob/main/img/Baner.png)

# ToDoList

Manage tasks from a Django website or the `todo` command. Both use the same accounts, SQLite database and task operations.

- Try the interactive checklist on the left phone or select **Start** on the right phone to create a task.
- Sign up or log in to save tasks. A guest draft stays in the current tab during sign-in when browser storage is available.
- Use **Profile** to view totals, filter by category, expand descriptions, edit tasks and confirm deletions. Completing a task clears it from the active list.
- Search the FAQs or explore the architecture diagrams in **About App**.
- Select **Pause motion** to turn off the effects. The 3D checklist loads only when visible and falls back to a CSS illustration on devices with limited resources, reduced motion or no WebGL 2.

# 📹 Demo

[Todo.webm](https://github.com/user-attachments/assets/c521945d-35a7-4fe5-8daf-1d51bfd1a53a)


## Run locally

CI runs on Python 3.12. These commands use Python 3.12 and a POSIX shell. Start from the directory where you want the checkout.

```sh
git clone https://github.com/Ghosts6/To-Do-List.git
cd To-Do-List/to_do_list
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

Run the remaining commands from the directory containing `manage.py`. Keep the same secret and database settings across sessions.

```sh
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
python manage.py migrate
python manage.py runserver
```

Open [Home](http://127.0.0.1:8000/home/) and choose **Log In** to sign up. In the local setup, password reset links appear in the server terminal and expire after one hour. The development server reads frontend assets directly. Python is sufficient to run the app.

Django creates `Logs/log.txt` beside `manage.py` on first startup. Each restart appends to the current log. Rotation keeps up to ten backups of 15 MiB each. The log directory is ignored by Git. On read-only checkouts and standalone wheel installs, messages still go to the console.

The default database is `db.sqlite3` next to `manage.py`. To use a fresh database, set `TODO_DATABASE` to an absolute path before running migrations. Use the same value for the server and CLI. Relative database paths resolve from the Django project directory.

```sh
export TODO_DATABASE="$PWD/local.sqlite3"
python manage.py migrate
```

Run `python manage.py createsuperuser` to manage users, tasks and FAQ records at [Django admin](http://127.0.0.1:8000/admin/). The FAQ data migration adds missing questions once and preserves custom answers.

## Categories

Open **Profile → Manage categories** to create, rename or delete custom categories. Use the arrows to reorder any category, sort by name or reset the order. Each account has its own list. The six defaults are permanent. Move tasks out before deleting a custom category, including completed tasks.

## CLI

The editable install above creates the `todo` command in the active Python environment. To install it into an existing environment, run `python -m pip install -e .` beside `manage.py`. You can also run `python -m service.cli` from that directory.

The CLI connects to the local database directly. It works with the web server stopped. If you install a wheel outside the checkout, point `TODO_DATABASE` to an existing migrated database and provide the same Django settings.

```sh
todo --help
todo --version
todo list --help
todo --user alex list
```

Set `TODO_USER` to your Django username or pass `--user` with a command. Each interactive command prompts for the account password. Replace `42` below with an ID returned by `add` or `list`.

```sh
export TODO_USER=alex
todo add "Review release notes" --category work --description "Check the examples"
todo list
todo list --category work --status in_progress
todo category add "Road trips"
todo category list
todo category move "Road trips" 1
todo category rename "Road trips" Travel
todo category sort az
todo category sort za
todo category reset
todo update 42 --category Travel
todo category delete Travel
todo show 42
todo update 42 --status in_progress --title "Review the final notes"
todo complete 42
todo list --status completed --json
todo list --all
todo update 42 --status pending
todo export --output tasks.json
todo delete 42
```

| Command | Behavior |
| --- | --- |
| `list` | Shows pending and in-progress tasks, newest first. Filter with `--category` and either `--status` or `--all`. |
| `show ID` | Includes the full description, creation time and update time. |
| `add TITLE` | Creates a pending task. The category defaults to `work`. The description is optional. |
| `update ID` | Accepts `--title`, `--description` and `--status`. Omitted fields stay unchanged. Use `--description ""` to clear the description. |
| `complete ID` | Sets the status to `completed`. The task remains available via `show`, `list --all` and `export`. |
| `delete ID` | Asks for confirmation. Use `--yes` for an intentional noninteractive deletion. |
| `export` | Writes JSON including completed tasks and dates. Accepts `--category`, `--status` and `--output FILE`. Refuses to replace an existing file. |

**Categories** include `work`, `personal`, `education`, `management`, `marketing_sales` and `customer_support`. The three statuses are `pending`, `in_progress` and `completed`.

### Scripting

Use `--password-stdin` to read one password line and `--json` for structured results. For example, with a secret supplied by your environment, run the following command.

```sh
printf '%s\n' "$TODO_PASSWORD" | todo --user alex --password-stdin list --json
```

Successful JSON goes to standard output. Lists and exports use a `tasks` array. Single-task commands return a `task` object. Errors go to standard error with an `error` field. Delete requires `--yes` in JSON mode and when using standard input for the password.

| Exit code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | Configuration, database or file error, or declined deletion |
| 2 | Invalid arguments, input or missing confirmation |
| 3 | Authentication failed |
| 4 | Task unavailable to this user |
| 130 | Interrupted input |

## Web API

The website uses Django sessions. For writes, send the current page’s CSRF token in `X-CSRFToken` along with your session cookie. Refresh the token after sign-in. Login and signup accept form data. Task, password recovery and password reset payloads use JSON.

| Method and path | Purpose |
| --- | --- |
| `POST /signup_api/`, `POST /login_api/`, `POST /logout/` | Register, sign in or sign out |
| `GET /check_authenticated/`, `GET /get_user_profile/` | Check the session and get the display name |
| `POST /forgot/` | Request an email with a password reset link |
| `POST /reset_pass_api/<uidb64>/<token>/` | Submit `new_password` and `confirm_password` |
| `GET /tasks/` | List the current user’s active tasks. Optional `?category=work` filter |
| `POST /tasks/create/` | Create a task with `title`, optional `description` and `category` |
| `GET /tasks/<id>/` | Get a task and its timestamps |
| `PUT /tasks/<id>/update/` | Update title, description or status |
| `DELETE /tasks/<id>/delete/` | Delete the selected task |
| `GET /faqs_api/` | Read FAQ entries managed in Django admin |

## Configuration and static files

Keep private settings outside version control. Use a deployment-specific `SECRET_KEY`, set `DJANGO_ALLOWED_HOSTS` to the comma-separated hostnames you serve and set `PUBLIC_BASE_URL` to the site’s canonical origin, including the scheme. Without a public base URL, reset links use the request origin.

For email delivery, use Django’s SMTP backend and configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` and `DEFAULT_FROM_EMAIL`. The console backend is for local development.

Run `python manage.py collectstatic --noinput` before serving a production build. WhiteNoise uses the compressed manifest. Fonts, icons, SweetAlert2, particles.js and the Three.js module are served locally. See [frontend dependencies and licenses](THIRD_PARTY.md).

## Checks

Run these commands from the directory containing `manage.py` with the virtual environment active.

```sh
python -m pip install -e '.[dev]'
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput
ruff check .
python manage.py test
python -m playwright install chromium
python manage.py test service.browser_tests
```

For locally installed Chrome, use `PLAYWRIGHT_CHANNEL=chrome python manage.py test service.browser_tests`. Browser tests use temporary accounts and an isolated SQLite database.

To run the same scenarios in Firefox and WebKit, install the additional browsers once and choose the engine for each run.

```sh
python -m playwright install firefox webkit
PLAYWRIGHT_BROWSER=firefox python manage.py test service.browser_tests
PLAYWRIGHT_BROWSER=webkit python manage.py test service.browser_tests
```

The optional frontend lint checks use Node 24.15 or newer in the 24.x line, or Node 26.

```sh
npm ci --ignore-scripts
npm run lint
```

[GitHub Actions](.github/workflows/django.yml) runs checks on pushes and pull requests to `main`.


## License

This project uses the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY.md) for bundled dependencies.
