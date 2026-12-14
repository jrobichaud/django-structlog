import unittest
from unittest.mock import patch

import django
from django.test import TestCase

from django_structlog import apps


class TestAppConfig(TestCase):
    def test_celery_enabled(self) -> None:
        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with (
            patch("django_structlog.celery.receivers.connect_signals") as mock_connect,
            self.settings(DJANGO_STRUCTLOG_CELERY_ENABLED=True),
        ):
            app.ready()
        mock_connect.assert_called_once()

    def test_celery_disabled(self) -> None:
        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with (
            patch("django_structlog.celery.receivers.connect_signals") as mock_connect,
            self.settings(DJANGO_STRUCTLOG_CELERY_ENABLED=False),
        ):
            app.ready()
        mock_connect.assert_not_called()

    def test_command_enabled(self) -> None:
        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with (
            patch("django_structlog.commands.connect_signals") as mock_connect,
            self.settings(DJANGO_STRUCTLOG_COMMAND_LOGGING_ENABLED=True),
        ):
            app.ready()
        mock_connect.assert_called_once()

    def test_command_disabled(self) -> None:
        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with (
            patch("django_structlog.commands.connect_signals") as mock_connect,
            self.settings(DJANGO_STRUCTLOG_COMMAND_LOGGING_ENABLED=False),
        ):
            app.ready()
        mock_connect.assert_not_called()

    @unittest.skipIf(django.VERSION < (6, 0), "Django 6.0+ required for native tasks")
    def test_django_tasks_enabled(self) -> None:
        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with (
            patch("django_structlog.tasks.receivers.connect_signals") as mock_connect,
            self.settings(DJANGO_STRUCTLOG_DJANGO_TASKS_ENABLED=True),
        ):
            app.ready()
        mock_connect.assert_called_once()

    @unittest.skipIf(django.VERSION < (6, 0), "Django 6.0+ required for native tasks")
    def test_django_tasks_disabled(self) -> None:
        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with (
            patch("django_structlog.tasks.receivers.connect_signals") as mock_connect,
            self.settings(DJANGO_STRUCTLOG_DJANGO_TASKS_ENABLED=False),
        ):
            app.ready()
        mock_connect.assert_not_called()
