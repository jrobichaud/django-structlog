from unittest.mock import patch

from celery.signals import (
    after_task_publish,
    before_task_publish,
    task_failure,
    task_prerun,
    task_rejected,
    task_retry,
    task_revoked,
    task_success,
    task_unknown,
)
from django.test import TestCase

from django_structlog import apps
from django_structlog.celery import steps
from django_structlog.celery.receivers import celery_receiver


class TestDjangoStructLogInitStep(TestCase):
    def test_call(self) -> None:
        with patch(
            "django_structlog.celery.steps.connect_worker_signals"
        ) as mock_connect:
            steps.DjangoStructLogInitStep(None)

        mock_connect.assert_called_once_with()

    def test_single_handler_per_signal_after_ready_and_step(self) -> None:
        signals = [
            before_task_publish,
            after_task_publish,
            task_prerun,
            task_retry,
            task_success,
            task_failure,
            task_revoked,
            task_unknown,
            task_rejected,
        ]

        # Start from a clean slate and restore the original state afterwards
        # so that other tests are not affected by the worker signals.
        for signal in signals:
            original_receivers = list(signal.receivers)
            self.addCleanup(self._restore, signal, original_receivers)
            signal.receivers[:] = []
            signal.sender_receivers_cache.clear()

        app = apps.DjangoStructLogConfig(
            "django_structlog", __import__("django_structlog")
        )
        with self.settings(DJANGO_STRUCTLOG_CELERY_ENABLED=True):
            app.ready()
        steps.DjangoStructLogInitStep(None)

        for signal in signals:
            handlers = [
                receiver
                for receiver in signal._live_receivers(None)
                if getattr(receiver, "__self__", None) is celery_receiver
            ]
            self.assertEqual(
                1,
                len(handlers),
                f"Expected exactly one handler for {signal.name}, got {handlers}",
            )

    @staticmethod
    def _restore(signal, original_receivers) -> None:
        signal.receivers[:] = original_receivers
        signal.sender_receivers_cache.clear()
