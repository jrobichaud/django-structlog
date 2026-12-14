from django.apps import AppConfig

from .app_settings import app_settings


class DjangoStructLogConfig(AppConfig):
    name = "django_structlog"

    def ready(self) -> None:
        if app_settings.CELERY_ENABLED:
            from .celery.receivers import connect_signals

            connect_signals()

        if app_settings.COMMAND_LOGGING_ENABLED:
            from .commands import connect_signals

            connect_signals()

        if app_settings.DJANGO_TASKS_ENABLED:
            from .tasks.receivers import connect_signals

            connect_signals()
