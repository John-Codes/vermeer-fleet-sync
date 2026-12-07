"""Capture WARNING+ log records during a sync so they are never invisible."""

import logging

MAX_WARNINGS = 50


class WarningCollector(logging.Handler):
    """Collect warning-and-above messages into a bounded list."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        if len(self.messages) < MAX_WARNINGS:
            self.messages.append(f"{record.name}: {record.getMessage()}"[:300])
