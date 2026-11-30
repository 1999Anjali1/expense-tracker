"""Small helpers: a logging decorator and money formatting."""
import functools
import logging

logger = logging.getLogger("tracker")


def log_action(func):
    """Decorator: writes every call of the wrapped method to the log file."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        logger.info("%s called with %s %s", func.__name__, args[1:], kwargs)
        return result
    return wrapper


def format_currency(amount: float, currency: str = "QAR") -> str:
    return f"{currency} {amount:,.2f}"
