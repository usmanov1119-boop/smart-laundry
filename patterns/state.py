"""STATE: each order stage is a class that knows the next stage and whether cancel is allowed."""


class InvalidTransition(Exception):
    pass


class OrderState:
    name = ""
    label = ""
    can_cancel = False

    def next_state(self):
        return None


class NewState(OrderState):
    name, label, can_cancel = "new", "Accepted", True

    def next_state(self):
        return WashingState()


class WashingState(OrderState):
    name, label = "washing", "Washing"

    def next_state(self):
        return DryingState()


class DryingState(OrderState):
    name, label = "drying", "Drying"

    def next_state(self):
        return ReadyState()


class ReadyState(OrderState):
    name, label = "ready", "Ready for pickup"

    def next_state(self):
        return DeliveredState()


class DeliveredState(OrderState):
    name, label = "delivered", "Delivered"


class CancelledState(OrderState):
    name, label = "cancelled", "Cancelled"


_STATES = {s.name: s for s in (NewState, WashingState, DryingState, ReadyState,
                               DeliveredState, CancelledState)}
FLOW = ["new", "washing", "drying", "ready", "delivered"]


def state_from_name(name):
    return _STATES[name]()


def advance(name):
    """Name of the next status or InvalidTransition if the order is finished."""
    nxt = state_from_name(name).next_state()
    if nxt is None:
        raise InvalidTransition(f"Order in status '{name}' cannot move forward")
    return nxt.name


def cancel(name):
    if not state_from_name(name).can_cancel:
        raise InvalidTransition("Only a new order can be cancelled")
    return CancelledState.name


def label_of(name):
    return state_from_name(name).label
