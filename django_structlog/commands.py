import uuid
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import structlog
from django_extensions.management.signals import (
    post_command,
    pre_command,
)

if TYPE_CHECKING:  # pragma: no cover
    import contextvars

logger = structlog.getLogger(__name__)


class DjangoCommandReceiver:
    stack: list[tuple[str, Mapping[str, "contextvars.Token[Any]"]]]

    def __init__(self) -> None:
        self.stack = []

    def pre_receiver(self, sender: type[Any], *args: Any, **kwargs: Any) -> None:
        command_id = str(uuid.uuid4())
        if len(self.stack):
            parent_command_id, _ = self.stack[-1]
            tokens = structlog.contextvars.bind_contextvars(
                parent_command_id=parent_command_id, command_id=command_id
            )
        else:
            tokens = structlog.contextvars.bind_contextvars(command_id=command_id)
        self.stack.append((command_id, tokens))

        logger.info(
            "command_started",
            command_name=sender.__module__.replace(".management.commands", ""),
        )

    def post_receiver(
        self, sender: type[Any], outcome: str, *args: Any, **kwargs: Any
    ) -> None:
        logger.info("command_finished")

        if len(self.stack):  # pragma: no branch
            _command_id, tokens = self.stack.pop()
            structlog.contextvars.reset_contextvars(**tokens)


django_command_receiver = DjangoCommandReceiver()


def connect_signals() -> None:
    pre_command.connect(django_command_receiver.pre_receiver)
    post_command.connect(django_command_receiver.post_receiver)
