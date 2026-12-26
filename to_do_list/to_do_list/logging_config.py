from logging import NullHandler
from logging.handlers import RotatingFileHandler


def project_log_handler(project_dir):
    """Open the checkout's log, keeping console logging usable anywhere else."""
    try:
        # A wheel has no project root. Avoid creating Logs inside site-packages.
        if not (project_dir / 'manage.py').is_file():
            return NullHandler()
        directory = project_dir / 'Logs'
        directory.mkdir(mode=0o700, exist_ok=True)
        return RotatingFileHandler(
            directory / 'log.txt', encoding='utf-8', maxBytes=15 * 1024 * 1024, backupCount=10,
        )
    except OSError:
        # Both loggers also have a console handler, including on read-only hosts.
        return NullHandler()
