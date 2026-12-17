"""FACADE: LaundryFacade gives the web routes a few simple methods and coordinates the other patterns."""
from dataclasses import asdict

import repository
from . import state
from .builder import OrderBuilder, ValidationError
from .command import AdvanceOrderCommand, CancelOrderCommand, CommandHistory
from .observer import (EmailNotifier, InAppNotifier, LoyaltyObserver, OrderEvent,
                       OrderSubject, SmsNotifier)


class LaundryFacade:
    def __init__(self):
        self.history = CommandHistory()               # Command: actions that can be undone
        self.subject = OrderSubject()                 # Observer: who listens to status changes
        self.subject.attach(InAppNotifier())
        self.subject.attach(EmailNotifier())
        self.subject.attach(SmsNotifier())
        self.subject.attach(LoyaltyObserver())

    # ---- helpers
    def _build(self, user_id, items, promo):
        user = repository.get_user(user_id) if user_id else None   # guests have no points
        builder = OrderBuilder(points=user["points"] if user else 0)   # Builder
        for item in items:
            builder.add_item(item.get("garment"), item.get("qty"), item.get("service"),
                             item.get("extras", []))
        return builder.with_promo(promo).build()

    # ---- public methods used by the web routes
    def price_preview(self, user_id, items, promo=""):
        """Calculate the price without saving anything."""
        return asdict(self._build(user_id, items, promo))

    def place_order(self, user_id, items, promo=""):
        order = self._build(user_id, items, promo)
        order_id = repository.insert_order(user_id, order)
        self.subject.notify(OrderEvent(order_id, user_id, None, "new"))
        return order_id

    def advance_order(self, order_id):
        command = AdvanceOrderCommand(self, order_id)             # Command
        return self.history.run(command)

    def cancel_order(self, order_id):
        command = CancelOrderCommand(self, order_id)              # Command
        return self.history.run(command)

    def undo_last(self):
        """Undo the last staff action; returns a text for the message on the page."""
        return self.history.undo_last().describe()

    # ---- receiver methods: the commands call these to really change the order
    def _order_or_error(self, order_id):
        data = repository.get_order(order_id)
        if data is None:
            raise ValidationError("Order not found")
        return data["order"]

    def advance_now(self, order_id):
        order = self._order_or_error(order_id)
        old, new = order["status"], state.advance(order["status"])    # State
        self._change(order, old, new)
        return old, new

    def cancel_now(self, order_id):
        order = self._order_or_error(order_id)
        old, new = order["status"], state.cancel(order["status"])     # State
        self._change(order, old, new)
        return old, new

    def restore_status(self, order_id, to_status, from_status):
        order = self._order_or_error(order_id)
        self._change(order, from_status, to_status)

    def _change(self, order, old, new):
        repository.set_status(order["id"], new)
        self.subject.notify(OrderEvent(order["id"], order["user_id"], old, new))
