import time
from typing import TYPE_CHECKING, Any, Optional, cast

import structlog
from celery import current_app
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

from ..app_settings import app_settings
from ..tasks.receivers import BaseTaskReceiver
from . import signals

if TYPE_CHECKING:  # pragma: no cover
    from types import TracebackType

logger = structlog.getLogger(__name__)


class CeleryReceiver(BaseTaskReceiver):
    _priority: str | None

    def __init__(self) -> None:
        self._priority = None

    def receiver_before_task_publish(
        self,
        sender: type[Any] | None = None,
        headers: dict[str, Any] | None = None,
        body: dict[str, str] | None = None,
        properties: dict[str, Any] | None = None,
        routing_key: str | None = None,
        **kwargs: dict[str, str],
    ) -> None:
        if current_app.conf.task_protocol < 2:
            return

        context = self.get_task_context()
        signals.modify_context_before_task_publish.send(
            sender=self.receiver_before_task_publish,
            context=context,
            task_routing_key=routing_key,
            task_properties=properties,
        )
        if properties:
            self._priority = properties.get("priority", None)
        cast(dict[str, Any], headers)["__django_structlog__"] = context

    def receiver_after_task_publish(
        self,
        sender: type[Any] | None = None,
        headers: dict[str, str | None] | None = None,
        body: dict[str, str | None] | None = None,
        routing_key: str | None = None,
        **kwargs: Any,
    ) -> None:
        properties = {}
        if self._priority is not None:
            properties["priority"] = self._priority
            self._priority = None

        logger.log(
            app_settings.CELERY_TASK_START_LOG_LEVEL,
            "task_enqueued",
            child_task_id=(
                headers.get("id")
                if headers
                else cast(dict[str, str | None], body).get("id")
            ),
            child_task_name=(
                headers.get("task")
                if headers
                else cast(dict[str, str | None], body).get("task")
            ),
            routing_key=routing_key,
            **properties,
        )

    def receiver_task_prerun(
        self, task_id: str, task: Any, *args: Any, **kwargs: Any
    ) -> None:
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(task_id=task_id)
        metadata = getattr(task.request, "__django_structlog__", {})
        self.bind_context(metadata)
        signals.bind_extra_task_metadata.send(
            sender=self.receiver_task_prerun, task=task, logger=logger
        )
        # Record the start time so we can log the task duration later.
        task.request._django_structlog_started_at = time.monotonic_ns()
        logger.log(
            app_settings.CELERY_TASK_START_LOG_LEVEL, "task_started", task=task.name
        )

    def receiver_task_retry(
        self,
        request: Any | None = None,
        reason: str | None = None,
        einfo: Any | None = None,
        **kwargs: Any,
    ) -> None:
        logger.log(
            app_settings.CELERY_TASK_RETRY_LOG_LEVEL, "task_retrying", reason=reason
        )

    def receiver_task_success(
        self, result: str | None = None, sender: Any | None = None, **kwargs: Any
    ) -> None:
        signals.pre_task_succeeded.send(
            sender=self.receiver_task_success, logger=logger, result=result
        )

        log_vars: dict[str, Any] = {}
        self.add_duration_ms(sender, log_vars)
        logger.log(
            app_settings.CELERY_TASK_SUCCESS_LOG_LEVEL, "task_succeeded", **log_vars
        )

    def receiver_task_failure(
        self,
        task_id: str | None = None,
        exception: Exception | None = None,
        traceback: Optional["TracebackType"] = None,
        einfo: Any | None = None,
        sender: type[Any] | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        log_vars: dict[str, Any] = {}
        log_vars["task_id"] = task_id
        self.add_duration_ms(sender, log_vars)
        throws = getattr(sender, "throws", ())
        if isinstance(exception, throws):
            logger.log(
                app_settings.CELERY_TASK_FAILURE_LOG_LEVEL,
                "task_failed",
                error=str(exception),
                **log_vars,
            )
        else:
            logger.exception(
                "task_failed",
                error=str(exception),
                exception=exception,
                **log_vars,
            )

    @classmethod
    def add_duration_ms(cls, task: type[Any] | None, log_vars: dict[str, Any]) -> None:
        if task and hasattr(task.request, "_django_structlog_started_at"):
            started_at: int = task.request._django_structlog_started_at
            log_vars["duration_ms"] = round(
                (time.monotonic_ns() - started_at) / 1_000_000
            )

    def receiver_task_revoked(
        self,
        request: Any,
        terminated: bool | None = None,
        signum: Any | None = None,
        expired: Any | None = None,
        **kwargs: Any,
    ) -> None:
        metadata = getattr(request, "__django_structlog__", {}).copy()
        metadata["task_id"] = request.id
        metadata["task"] = request.task

        logger.log(
            app_settings.CELERY_TASK_REVOKED_LOG_LEVEL,
            "task_revoked",
            terminated=terminated,
            signum=signum.value if signum is not None else None,
            signame=signum.name if signum is not None else None,
            expired=expired,
            **metadata,
        )

    def receiver_task_unknown(
        self,
        message: str | None = None,
        exc: Exception | None = None,
        name: str | None = None,
        id: str | None = None,
        **kwargs: Any,
    ) -> None:
        logger.log(
            app_settings.CELERY_TASK_ERROR_LOG_LEVEL,
            "task_not_found",
            task=name,
            task_id=id,
        )

    def receiver_task_rejected(
        self, message: Any, exc: Exception | None = None, **kwargs: Any
    ) -> None:
        logger.exception(
            "task_rejected", task_id=message.properties.get("correlation_id")
        )


celery_receiver = CeleryReceiver()


def connect_signals() -> None:
    before_task_publish.connect(celery_receiver.receiver_before_task_publish)
    after_task_publish.connect(celery_receiver.receiver_after_task_publish)


def connect_worker_signals() -> None:
    before_task_publish.connect(celery_receiver.receiver_before_task_publish)
    after_task_publish.connect(celery_receiver.receiver_after_task_publish)
    task_prerun.connect(celery_receiver.receiver_task_prerun)
    task_retry.connect(celery_receiver.receiver_task_retry)
    task_success.connect(celery_receiver.receiver_task_success)
    task_failure.connect(celery_receiver.receiver_task_failure)
    task_revoked.connect(celery_receiver.receiver_task_revoked)
    task_unknown.connect(celery_receiver.receiver_task_unknown)
    task_rejected.connect(celery_receiver.receiver_task_rejected)
