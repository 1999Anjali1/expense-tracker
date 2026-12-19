"""Exchange rates for expenses paid in another currency.

The rate of a day comes from the free currency-api (no key needed; daily rates, QAR included).
It is saved in the exchange_rates table, so each currency pair is downloaded once per day at
most. If both addresses fail, the user can type the rate themselves (e.g. from their bank).
"""
import json
import logging
import urllib.request
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ExchangeRate

logger = logging.getLogger("app")


class RateUnavailable(Exception):
    """No rate could be found (the message is shown to the user)."""


def _download(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "smart-expense-tracker"})
    with urllib.request.urlopen(request, timeout=8) as response:  # noqa: S310 (our own URLs)
        data: dict = json.load(response)
        return data


def _fetch(base: str, quote: str, day: date) -> float:
    """Download the rate (tries each address in EXCHANGE_RATES_URLS in turn)."""
    # A dated file first ("latest" can be cached by the CDN for days); for today, "latest"
    # is the fallback in case today's file is not published yet.
    tags = [day.isoformat()] + (["latest"] if day >= date.today() else [])
    for tag in tags:
        for template in settings.exchange_rates_urls.split(","):
            url = template.strip().format(day=tag, base=base.lower())
            try:
                rate = _download(url)[base.lower()][quote.lower()]
                if isinstance(rate, int | float) and rate > 0:
                    return float(rate)
            except Exception as error:                   # network, JSON, missing currency
                logger.warning("Exchange rate download failed (%s): %s", url.split("/")[2],
                               error)
    raise RateUnavailable(f"Could not get the {base} to {quote} rate. Type the rate yourself.")


def get_rate(db: Session, base: str, quote: str, day: date) -> float:
    """How many `quote` one `base` was worth on `day` (1 INR = 0.0437 QAR)."""
    if base == quote:
        return 1.0
    day = min(day, date.today())
    saved = db.scalar(select(ExchangeRate.rate).where(
        ExchangeRate.base == base, ExchangeRate.quote == quote, ExchangeRate.day == day))
    if saved is not None:
        return saved
    rate = _fetch(base, quote, day)
    try:
        db.add(ExchangeRate(base=base, quote=quote, day=day, rate=rate))
        db.commit()
    except IntegrityError:          # another request saved the same rate at the same moment
        db.rollback()
    return rate


def convert(db: Session, data, home_currency: str) -> None:
    """Fill in `amount` (in the user's currency) for an expense paid in another currency.
    Works on ExpenseCreate / ExpenseUpdate in place."""
    foreign = data.original_currency
    if foreign is None or foreign == home_currency:
        if foreign is not None:                  # "paid 80 QAR" in QAR: just 80
            data.amount = data.original_amount
        data.original_currency = data.original_amount = data.exchange_rate = None
        return
    if data.exchange_rate is None:
        data.exchange_rate = round(get_rate(db, foreign, home_currency, data.spent_on), 8)
    data.amount = round(data.original_amount * data.exchange_rate, 2)
    if data.amount <= 0:
        raise RateUnavailable("The amount is too small to convert")
