"""Custom exceptions - one base class so the app can catch all of its own errors in one place."""


class TrackerError(Exception):
    """Base class for all expense tracker errors."""


class InvalidExpenseError(TrackerError):
    """Raised when expense data is not valid (e.g. negative amount)."""


class ExpenseNotFoundError(TrackerError):
    """Raised when an expense id does not exist."""


class StorageError(TrackerError):
    """Raised when the data file cannot be read."""
