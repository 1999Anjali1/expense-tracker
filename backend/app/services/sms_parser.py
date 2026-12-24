"""Read a bank SMS: is it a payment, how much, where, when, with which card?

Pure functions (no database), so every bank format is easy to test. Supports the CBQ format
word for word, plus a general reader for the usual wording of other banks ("purchase of",
"debited", "spent"…). Messages that are not spending are recognised and ignored: one-time
passwords, declined payments and advertisements.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal

Kind = Literal["payment", "refund", "withdrawal", "ignored", "unclear"]

CURRENCIES = ("QAR", "AED", "SAR", "KWD", "BHD", "OMR", "INR", "USD", "EUR", "GBP")
_CUR = "|".join(CURRENCIES)
_NUMBER = r"\d[\d,]*(?:\.\d{1,3})?"


@dataclass
class ParsedSms:
    kind: Kind
    amount: float | None = None
    currency: str | None = None
    merchant: str | None = None
    card_last4: str | None = None
    paid_at: datetime | None = None   # from the SMS (bank's local time); None if it has no date
    reason: str = ""                  # why it was ignored, or what is unclear


# ---------- What the message is about ----------

_OTP = re.compile(
    r"\b(otp|one[- ]time (password|pin|code)|verification code|passcode|do not share)\b", re.I)
_FAILED = re.compile(
    r"\b(declined|failed|unsuccessful|not successful|rejected|insufficient funds?)\b", re.I)
_ADVERT = re.compile(
    r"\b(offer|promo(tion)?|congratulations|apply now|win\b|exclusive deal|discount|t&c)", re.I)
_REFUND = re.compile(r"\b(refund(ed)?|revers(al|ed)|credited to your card)\b", re.I)
_WITHDRAWAL = re.compile(r"\b(atm|cash withdrawal|withdrawn|withdrawal)\b", re.I)
_PAYMENT = re.compile(
    r"\b(was used for|used for|purchase|spent|debited|paid|payment of|transaction of|pos)\b", re.I)

# "Balance: QAR 1,109.75", "Avl Bal QAR 50.00", "Available Limit: QAR 4,938.36" (credit card):
# removed before looking for the amount
_BALANCE = re.compile(
    rf"\b(?:available\s+|avl\.?\s*)?(?:balance|bal|(?:credit\s+)?limit)\.?\s*(?:is)?\s*:?\s*(?:{_CUR})?\s*-?{_NUMBER}(?:\s*(?:{_CUR}))?",
    re.I)
_AMOUNT_BEFORE = re.compile(rf"\b({_CUR})\s?({_NUMBER})", re.I)        # QAR 20.12
_AMOUNT_AFTER = re.compile(rf"\b({_NUMBER})\s?({_CUR})\b", re.I)       # 20.12 QAR

# ---------- Card, shop and time ----------

_CARD = re.compile(r"(?:\*+\s?|x{2,}|ending (?:with |in )?|card no\.?\s*\S*?)(\d{4})\b", re.I)
_CBQ = re.compile(
    rf"was used for\s+({_CUR})\s?({_NUMBER})\s+at\s+(.+?)"          # amount, shop
    rf"\s+at\s+(\d{{1,2}}:\d{{2}})\s+(\d{{1,2}}-[A-Za-z]{{3}}-\d{{2,4}})",  # time, date
    re.I)
_MERCHANT = re.compile(
    r"\b(?:at|@|to|from|merchant:?)\s+(?!\d)([A-Za-z0-9][\w&'./*\- ]{1,60}?)"
    r"(?=\s+(?:on|at|dated|ref|using|with|via|for|has|have|was|is)\b|[,;\n]|\.(?=\s|$)|\s+\d{1,2}[-/:]|$)",
    re.I)
_TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?::\d{2})?\b")
_DATES = [
    (re.compile(r"\b(\d{1,2})-([A-Za-z]{3})-(\d{2,4})\b"), "dmy_name"),     # 19-Dec-26
    (re.compile(r"\b(\d{1,2}) ([A-Za-z]{3}) (\d{4})\b"), "dmy_name"),       # 19 Dec 2026
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "ymd"),                    # 2026-12-19
    (re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b"), "dmy"),      # 19/12/2026
]
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

# Company endings that only make the shop name longer: "Talabat QFC LLC" -> "Talabat"
_LEGAL = re.compile(
    r"(?:[\s,.-]+(?:qfc|llc|l\.l\.c|w\.?l\.?l|qpsc|q\.p\.s\.c|qsc|spc|co|company|ltd|limited|"
    r"trading|est|establishment|doha|qatar|qa))+\.?$", re.I)


def parse(text: str) -> ParsedSms:
    """Read one bank SMS."""
    flat = " ".join(text.split())          # one line: banks break lines anywhere
    if not flat:
        return ParsedSms("ignored", reason="Empty message")
    if _OTP.search(flat):
        return ParsedSms("ignored", reason="One-time password")
    if _FAILED.search(flat):
        return ParsedSms("ignored", reason="Declined or failed payment")

    card = _card(flat)
    cbq = _CBQ.search(flat)
    if cbq:                                  # the CBQ format: read every field exactly
        currency, number, shop, hhmm, day = cbq.groups()
        return ParsedSms("payment", _number(number), currency.upper(), clean_merchant(shop), card,
                         _join(_date(day), _clock(hhmm)))

    found = _amount(_BALANCE.sub(" ", flat))
    if found is None:
        reason = "Advertisement" if _ADVERT.search(flat) else "No amount in the message"
        return ParsedSms("ignored", reason=reason)
    amount, currency = found
    if _ADVERT.search(flat) and not _PAYMENT.search(flat):
        return ParsedSms("ignored", reason="Advertisement")

    shop = _merchant(flat)
    when = _when(flat)
    if _REFUND.search(flat):
        kind: Kind = "refund"
    elif _WITHDRAWAL.search(flat):
        kind = "withdrawal"
    elif _PAYMENT.search(flat):
        kind = "payment"
    else:
        return ParsedSms("unclear", amount, currency, shop, card, when,
                         reason="Could not tell if this is a payment")
    return ParsedSms(kind, amount, currency, shop, card, when)


def clean_merchant(name: str) -> str:
    """'TALABAT QFC LLC' -> 'Talabat'. Keeps the name readable; never returns empty."""
    name = " ".join(name.split()).strip(" .,-*")
    name = _without_card_network_parts(name)
    short = _LEGAL.sub("", name).strip(" .,-") or name
    short = _whole_last_word(short)
    if short.isupper() or short.islower():
        # ALL CAPS from the bank: "CARREFOUR CITY" -> "Carrefour City", but keep "ATM", "QNB",
        # "KFC"; each part of "BASKIN ROBBINS-LULU" too -> "Baskin Robbins-Lulu"
        short = " ".join(word if len(word) <= 3 and word.isupper()
                         else "-".join(part.capitalize() for part in word.split("-"))
                         for word in short.split())
    return short[:100]


# Payment companies put their name before a "*": "PAYPAL *NETFLIX" is Netflix
_PAID_THROUGH = {"paypal", "sq", "sp", "google", "gpay", "apple", "amzn", "fs", "2co"}
# Words the card network adds after a "*": "UBER * PENDING Vorde" is Uber
_STATUS_WORDS = re.compile(
    r"\b(pending|trip|eats|help\.uber\.com|temporary hold|pre-?auth)\b.*$", re.I)


def _without_card_network_parts(name: str) -> str:
    if "*" not in name:
        return name
    before, _, after = (part.strip() for part in name.partition("*"))
    if before.lower() in _PAID_THROUGH and after:
        return _STATUS_WORDS.sub("", after).strip(" *") or after
    return before or after


# Banks cut long names at about 20 letters: "GARAM MASALA RESTAUR" -> "Garam Masala Restaurant"
_CUT_WORDS = ["restaurant", "supermarket", "hypermarket", "pharmacy", "cafeteria", "trading",
              "services", "international", "electronics", "boutique", "bakery", "station"]


def _whole_last_word(name: str) -> str:
    words = name.split(" ")
    last = words[-1]
    if len(words) > 1 and len(last) >= 5 and last.isalpha():
        for word in _CUT_WORDS:
            if word.startswith(last.lower()) and word != last.lower():
                words[-1] = word.upper() if last.isupper() else word.capitalize()
                break
    return " ".join(words)


def mask(text: str) -> str:
    """The SMS as stored: card and account numbers and the balance are hidden."""
    text = _BALANCE.sub("Balance: •••", text)
    text = re.sub(r"\b\d{8,19}\b", lambda m: "•••" + m.group()[-4:], text)   # long numbers
    return text.strip()[:1000]


# ---------- helpers ----------

def _number(text: str) -> float:
    return round(float(text.replace(",", "")), 2)


def _amount(text: str) -> tuple[float, str] | None:
    match = _AMOUNT_BEFORE.search(text)
    if match:
        return _number(match.group(2)), match.group(1).upper()
    match = _AMOUNT_AFTER.search(text)
    if match:
        return _number(match.group(1)), match.group(2).upper()
    return None


def _card(text: str) -> str | None:
    match = _CARD.search(text)
    return match.group(1) if match else None


def _merchant(text: str) -> str | None:
    for match in _MERCHANT.finditer(_BALANCE.sub(" ", text)):
        name = match.group(1).strip()
        if name and not re.fullmatch(rf"({_CUR}|your|the|card|account|a|an)\b.*", name, re.I):
            return clean_merchant(name)
    return None


def _date(text: str) -> date | None:
    for pattern, style in _DATES:
        match = pattern.search(text)
        if not match:
            continue
        a, b, c = match.groups()
        try:
            if style == "dmy_name":
                month = _MONTHS.get(b[:3].lower())
                return date(_year(c), month, int(a)) if month else None
            if style == "ymd":
                return date(int(a), int(b), int(c))
            return date(_year(c), int(b), int(a))
        except ValueError:          # e.g. 31-02: not a date
            return None
    return None


def _year(text: str) -> int:
    year = int(text)
    return 2000 + year if year < 100 else year


def _clock(text: str) -> time | None:
    match = _TIME.search(text)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    return time(hour, minute) if hour < 24 and minute < 60 else None


def _join(day: date | None, clock: time | None) -> datetime | None:
    if day is None:
        return None
    return datetime.combine(day, clock or time(0, 0))


def _when(text: str) -> datetime | None:
    return _join(_date(text), _clock(text))


# ---------- category from the shop name ----------

# Built-in guesses; what the user corrects is remembered per user (and wins over these).
MERCHANT_CATEGORIES: list[tuple[str, str]] = [
    (r"talabat|snoonu|carrefour|lulu|monoprix|al ?meera|rafeeq|deliveroo|keeta|kfc|mcdonald|"
     r"burger|pizza|starbucks|tim hortons|costa|karak|restaurant|cafe|coffee|bakery|"
     r"supermarket|hypermarket|grocery|family food", "Food"),
    (r"karwa|uber|careem|woqod|petrol|fuel|metro|mowasalat|parking|taxi|limo", "Transport"),
    (r"ooredoo|vodafone|kahramaa|netflix|spotify|osn|shahid|apple\.com|google|icloud|"
     r"insurance|rent|school|tuition", "Bills"),
    (r"amazon|noon|ikea|lc ?waikiki|centrepoint|h&m|zara|shein|jarir|virgin|max fashion|"
     r"splash|home ?centre|sharaf|lulu online|mall|store|shop", "Shopping"),
    (r"pharmacy|hospital|clinic|hamad|aster|sidra|wellcare|al ?ahli|medical|dental|optic",
     "Health"),
]


def guess_category(merchant: str | None) -> str:
    if merchant:
        for pattern, category in MERCHANT_CATEGORIES:
            if re.search(pattern, merchant, re.I):
                return category
    return "Other"


def merchant_key(merchant: str) -> str:
    """How a shop is remembered: 'Talabat', 'TALABAT ' and 'talabat' are the same shop."""
    return " ".join(merchant.lower().split())[:100]
