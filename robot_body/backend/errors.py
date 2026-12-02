"""Errors every backend raises for contract problems (engine errors pass through unchanged)."""


class BackendError(RuntimeError):
    """Base of all backend contract errors."""


class Unsupported(BackendError):
    """The backend lacks a capability the call needs."""


class NotLoaded(BackendError):
    """The backend was used before load_world (sim) or connect (hardware)."""


class Refused(BackendError):
    """A command was refused; `reason` says why (bad name, non-finite value, safety)."""

    def __init__(self, reason):  # keep the reason both as the message and as an attribute
        super().__init__(reason)  # the message is what a log or a traceback shows
        self.reason = reason  # kept as an attribute for logs and tests
