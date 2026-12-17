"""OBSERVER: when an order status changes, attached observers (in-app, e-mail, SMS, loyalty) react."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import repository
from .adapter import LegacySmsAdapter
from .singleton import AppConfig
from .state import label_of


@dataclass
class OrderEvent:
    order_id: int
    user_id: int
    old_status: Optional[str]
    new_status: str


def message_for(event):
    if event.old_status is None:
        return f"Order #{event.order_id} is accepted."
    if event.new_status == "cancelled":
        return f"Order #{event.order_id} was cancelled."
    return f"Order #{event.order_id}: {label_of(event.new_status)}."


class Observer(ABC):
    @abstractmethod
    def update(self, event):
        """React to the event."""


class OrderSubject:
    """The thing that is observed."""

    def __init__(self):
        self._observers = []

    def attach(self, observer):
        self._observers.append(observer)

    def detach(self, observer):
        self._observers.remove(observer)

    def notify(self, event):
        for observer in self._observers:
            observer.update(event)


class InAppNotifier(Observer):
    def update(self, event):
        repository.add_notification(event.user_id, event.order_id, message_for(event), "app")


class _OutboxNotifier(Observer):
    channel = ""

    def update(self, event):
        user = repository.get_user(event.user_id)
        line = f"[{repository.now()}] {self.channel.upper()} to {user['username']}: {message_for(event)}\n"
        with open(AppConfig().outbox_path, "a", encoding="utf-8") as outbox:
            outbox.write(line)


class EmailNotifier(_OutboxNotifier):
    channel = "email"


class SmsNotifier(Observer):
    """Sends SMS through an SmsProvider.  The default provider is an ADAPTER around a
    foreign gateway class, so this observer does not depend on that class."""

    def __init__(self, provider=None):
        self.provider = provider or LegacySmsAdapter()

    def update(self, event):
        user = repository.get_user(event.user_id)
        self.provider.send(user["username"], message_for(event))


class LoyaltyObserver(Observer):
    """1 point for every 100 tenge of a delivered order."""

    def update(self, event):
        if event.new_status != "delivered":
            return
        order = repository.get_order(event.order_id)["order"]
        repository.add_points(event.user_id, order["total"] // 100)
