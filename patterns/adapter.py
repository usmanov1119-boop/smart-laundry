"""ADAPTER: lets our code use a foreign SMS class through the interface it expects (send)."""
from abc import ABC, abstractmethod

import repository
from .singleton import AppConfig


class SmsProvider(ABC):
    """Interface our app expects (Target)."""

    @abstractmethod
    def send(self, username, text):
        """Send an SMS to the user."""


class LegacySmsGateway:
    """Foreign class (Adaptee): different method name and parameters. Writes to outbox.log."""

    def push_message(self, recipient_id, body, priority=0):
        line = f"[{repository.now()}] SMS to {recipient_id}: {body}\n"
        with open(AppConfig().outbox_path, "a", encoding="utf-8") as outbox:
            outbox.write(line)
        return 0  # 0 = success


class LegacySmsAdapter(SmsProvider):
    """Adapter: looks like SmsProvider, calls LegacySmsGateway inside."""

    def __init__(self, gateway=None):
        self._gateway = gateway or LegacySmsGateway()

    def send(self, username, text):
        status = self._gateway.push_message(recipient_id=username, body=text)
        if status != 0:
            raise RuntimeError(f"SMS gateway error {status}")
