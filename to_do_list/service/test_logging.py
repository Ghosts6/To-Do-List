import logging
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase

from to_do_list.logging_config import project_log_handler


class ProjectLoggingTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.directory = self.root / 'Logs'
        self.log = self.directory / 'log.txt'

    def write_entry(self, message):
        with closing(project_log_handler(self.root)) as handler:
            handler.handle(logging.makeLogRecord({'msg': message}))

    def test_fresh_checkout_creates_log_and_restarts_append(self):
        (self.root / 'manage.py').touch()
        self.write_entry('First start')
        self.write_entry('Résumé')
        self.assertEqual(self.log.read_text(encoding='utf-8').splitlines(), ['First start', 'Résumé'])

    def test_existing_directory_with_no_log(self):
        (self.root / 'manage.py').touch()
        self.directory.mkdir()
        self.write_entry('New log')
        self.assertEqual(self.log.read_text(encoding='utf-8').strip(), 'New log')

    def test_read_only_checkout_keeps_console_logging(self):
        (self.root / 'manage.py').touch()
        with patch.object(Path, 'mkdir', side_effect=PermissionError):
            self.assertIsInstance(project_log_handler(self.root), logging.NullHandler)
        self.log.mkdir(parents=True)
        self.assertIsInstance(project_log_handler(self.root), logging.NullHandler)
        for name in ('django', 'service'):
            self.assertIn('console', settings.LOGGING['loggers'][name]['handlers'])

    def test_installed_package_does_not_create_a_log_directory(self):
        self.write_entry('Installed wheel')
        self.assertFalse(self.directory.exists())
