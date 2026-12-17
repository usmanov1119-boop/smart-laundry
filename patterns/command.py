"""COMMAND: each staff action is an object with execute() and undo(); CommandHistory keeps them for Undo."""
from abc import ABC, abstractmethod


class UndoError(Exception):
    """Nothing to undo, or undo is not allowed."""


class Command(ABC):
    @abstractmethod
    def execute(self):
        """Do the action."""

    @abstractmethod
    def undo(self):
        """Reverse the action."""

    @abstractmethod
    def describe(self):
        """Short text for the history list."""


class _StatusCommand(Command):
    def __init__(self, receiver, order_id):
        self.receiver = receiver  # the facade (Receiver)
        self.order_id = order_id
        self.old_status = None
        self.new_status = None

    def undo(self):
        if self.new_status == "delivered":
            raise UndoError("A delivered order cannot be undone (loyalty points were given).")
        self.receiver.restore_status(self.order_id, self.old_status, self.new_status)

    def describe(self):
        return f"{self.action} order #{self.order_id}: {self.old_status} -> {self.new_status}"


class AdvanceOrderCommand(_StatusCommand):
    action = "Advance"

    def execute(self):
        self.old_status, self.new_status = self.receiver.advance_now(self.order_id)
        return self.new_status


class CancelOrderCommand(_StatusCommand):
    action = "Cancel"

    def execute(self):
        self.old_status, self.new_status = self.receiver.cancel_now(self.order_id)
        return self.new_status


class CommandHistory:
    """Invoker: keeps executed commands in a stack."""

    def __init__(self, limit=50):
        self._done = []
        self._limit = limit

    def run(self, command):
        result = command.execute()  # if it fails, it is not stored
        self._done.append(command)
        del self._done[:-self._limit]
        return result

    def undo_last(self):
        if not self._done:
            raise UndoError("Nothing to undo.")
        command = self._done[-1]
        command.undo()  # if it fails, the command stays in history
        self._done.pop()
        return command

    def recent(self, count=5):
        return [c.describe() for c in reversed(self._done[-count:])]
