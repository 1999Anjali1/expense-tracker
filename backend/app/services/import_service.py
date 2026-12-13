"""Read a bank statement (CSV), guess its columns, and suggest a category for each row.

Nothing is saved while previewing. The user checks the rows, then a second request
imports the ones they chose.
"""
import csv
import io
import re
from collections import Counter
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Expense
from app.schemas import (
    AmountSign,
    CategorySource,
    ColumnMapping,
    ImportPreview,
    ImportRow,
)

MAX_BYTES = 1_000_000          # 1 MB is thousands of transactions
MAX_ROWS = 2000


class StatementError(Exception):
    """The file cannot be used at all (wrong type, empty, no date column...)."""


# ---------- 1. Reading the file ----------
def decode(raw: bytes) -> str:
    """Banks export in UTF-8 (sometimes with a BOM) or older Windows encodings."""
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def read_table(text: str) -> tuple[list[str], list[list[str]]]:
    """Split the text into a header and rows. Works with , ; tab and | separators."""
    sample = text[:5000]
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [row for row in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in row)]
    if len(rows) < 2:
        raise StatementError("The file has no transactions (it needs a header row and data rows)")
    header = [name.strip() for name in rows[0]]
    return header, rows[1:MAX_ROWS + 1]


# ---------- 2. Guessing the columns ----------
NAMES = {
    "date": ["transaction date", "posting date", "value date", "booking date", "date"],
    "description": ["description", "details", "narration", "narrative", "merchant", "payee",
                    "particulars", "memo", "transaction details", "reference"],
    "amount": ["amount", "transaction amount", "value"],
    "debit": ["debit", "debit amount", "withdrawal", "withdrawals", "money out", "paid out", "dr"],
    "credit": ["credit", "credit amount", "deposit", "deposits", "money in", "paid in", "cr"],
}


def find_column(header: list[str], kind: str) -> str | None:
    lowered = {name.lower(): name for name in header}
    for wanted in NAMES[kind]:                        # exact name first
        if wanted in lowered:
            return lowered[wanted]
    for wanted in NAMES[kind]:                        # then "contains", e.g. "Amount (QAR)"
        for low, name in lowered.items():
            if len(wanted) > 2 and wanted in low:
                return name
    return None


DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y",
                "%d %b %Y", "%d-%b-%Y", "%d %B %Y", "%b %d, %Y", "%Y/%m/%d"]


def parse_date(value: str, fmt: str) -> date:
    return datetime.strptime(value.strip(), fmt).date()


def guess_date_format(values: list[str]) -> str:
    """The format that reads the most samples (at least 80% of them). On a tie, day-first
    wins, as in Qatar, India and the UK; the user can change it if it is wrong."""
    samples = [v for v in values if v.strip()][:50]

    def readable(fmt: str) -> int:
        count = 0
        for value in samples:
            try:
                parse_date(value, fmt)
                count += 1
            except ValueError:
                pass
        return count

    best = max(DATE_FORMATS, key=readable)          # max keeps the FIRST best on a tie
    if not samples or readable(best) < len(samples) * 0.8:
        raise StatementError("Could not read the dates. Choose the date format yourself.")
    return best


AMOUNT_JUNK = re.compile(r"[^\d.\-()]")


def parse_amount(value: str) -> float | None:
    """'QAR 1,234.50' -> 1234.5, '(45.00)' -> -45.0, '45.00 DR' -> -45.0, '' -> None."""
    text = value.strip()
    if not text:
        return None
    upper = text.upper()
    negative = upper.endswith("DR") or (text.startswith("(") and text.endswith(")"))
    cleaned = AMOUNT_JUNK.sub("", text.replace(",", "")).strip("()")
    if cleaned in ("", "-", "."):
        return None
    number = float(cleaned)
    return -abs(number) if negative else number


def guess_mapping(header: list[str], rows: list[list[str]]) -> ColumnMapping:
    date_col = find_column(header, "date")
    description_col = find_column(header, "description")
    if date_col is None or description_col is None:
        raise StatementError("Could not find the date and description columns. Choose them below.")
    amount_col = find_column(header, "amount")
    debit_col = find_column(header, "debit")
    credit_col = find_column(header, "credit")
    if debit_col:
        amount_col = None              # separate in/out columns are clearer than one amount
    if amount_col is None and debit_col is None:
        raise StatementError("Could not find an amount (or debit) column. Choose it below.")

    index = header.index(date_col)
    fmt = guess_date_format([row[index] for row in rows if len(row) > index])

    sign = AmountSign.NEGATIVE_IS_SPENDING
    if amount_col:                     # if (almost) nothing is negative, spending is positive
        i = header.index(amount_col)
        amounts = [parse_amount(row[i]) for row in rows if len(row) > i]
        numbers = [a for a in amounts if a]
        if numbers and sum(a < 0 for a in numbers) < len(numbers) * 0.1:
            sign = AmountSign.POSITIVE_IS_SPENDING
    return ColumnMapping(date=date_col, description=description_col, amount=amount_col,
                         debit=debit_col, credit=credit_col, date_format=fmt, sign=sign)


# ---------- 3. Suggesting a category ----------
KEYWORDS: dict[Category, list[str]] = {
    Category.FOOD: ["talabat", "snoonu", "carrefour", "lulu", "monoprix", "al meera", "meera",
                    "spinneys", "grocery", "supermarket", "hypermarket", "restaurant", "cafe",
                    "coffee", "starbucks", "costa", "kfc", "mcdonald", "burger", "pizza",
                    "bakery", "karak", "deliveroo", "zomato", "swiggy", "food"],
    Category.TRANSPORT: ["karwa", "uber", "careem", "metro", "woqod", "petrol", "fuel", "taxi",
                         "parking", "toll", "qatar airways", "airline", "bus"],
    Category.BILLS: ["ooredoo", "vodafone", "kahramaa", "electricity", "water bill", "internet",
                     "rent", "insurance", "netflix", "spotify", "subscription", "utility",
                     "school fee", "tuition"],
    Category.SHOPPING: ["amazon", "noon", "ikea", "zara", "h&m", "centrepoint", "max fashion",
                        "mall", "shein", "apple store", "jarir", "virgin megastore", "lc waikiki"],
    Category.HEALTH: ["pharmacy", "hospital", "clinic", "hamad medical", "hmc", "dental",
                      "doctor", "medical", "aster", "boots", "gym", "fitness"],
}

WORDS = re.compile(r"[a-z&]+")
NOISE = {"pos", "purchase", "card", "debit", "payment", "online", "txn", "ref", "the", "doha",
         "qatar", "qa", "qar", "visa", "mastercard", "apple", "pay", "to", "at", "from", "wll"}


def merchant_key(description: str) -> str:
    """'POS PURCHASE LULU HYPERMARKET DOHA 4411' -> 'lulu hypermarket' (first 2 real words)."""
    words = [w for w in WORDS.findall(description.lower()) if w not in NOISE and len(w) > 1]
    return " ".join(words[:2])


def learned_categories(db: Session, user_id: int) -> dict[str, Category]:
    """From the user's own expenses: merchant -> the category they use most for it."""
    counts: dict[str, Counter[str]] = {}
    rows = db.execute(select(Expense.description, Expense.category)
                      .where(Expense.user_id == user_id)
                      .order_by(Expense.id.desc()).limit(5000)).all()
    for description, category in rows:
        key = merchant_key(description)
        if key:
            counts.setdefault(key, Counter())[category] += 1
    return {key: Category(counter.most_common(1)[0][0]) for key, counter in counts.items()}


def suggest_category(description: str,
                     learned: dict[str, Category]) -> tuple[Category, CategorySource]:
    key = merchant_key(description)
    if key in learned:
        return learned[key], CategorySource.LEARNED
    text = description.lower()
    for category, words in KEYWORDS.items():
        if any(word in text for word in words):
            return category, CategorySource.KEYWORD
    return Category.OTHER, CategorySource.DEFAULT


# ---------- 4. Putting it together ----------
def existing_keys(db: Session, user_id: int, start: date, end: date) -> set[tuple]:
    """(date, amount, lower-case text) of expenses already saved in the file's date range."""
    rows = db.execute(select(Expense.spent_on, Expense.amount, func.lower(Expense.description))
                      .where(Expense.user_id == user_id, Expense.spent_on >= start,
                             Expense.spent_on <= end)).all()
    return {(spent_on, round(amount, 2), text.strip()) for spent_on, amount, text in rows}


def spending_amount(row: list[str], header: list[str], mapping: ColumnMapping) -> float | None:
    """How much was SPENT in this row (positive), or None if it is money coming in / empty."""
    def cell(column: str | None) -> str:
        if column is None:
            return ""
        i = header.index(column)
        return row[i] if i < len(row) else ""

    if mapping.debit:
        debit = parse_amount(cell(mapping.debit))
        return abs(debit) if debit else None
    value = parse_amount(cell(mapping.amount))
    if not value:
        return None
    if mapping.sign == AmountSign.NEGATIVE_IS_SPENDING:
        return -value if value < 0 else None
    return value if value > 0 else None


def preview(db: Session, user_id: int, raw: bytes,
            mapping: ColumnMapping | None = None) -> ImportPreview:
    if len(raw) > MAX_BYTES:
        raise StatementError("The file is too big (1 MB at most)")
    header, rows = read_table(decode(raw))
    if mapping is None:
        mapping = guess_mapping(header, rows)
    for column in (mapping.date, mapping.description, mapping.amount, mapping.debit,
                   mapping.credit):
        if column is not None and column not in header:
            raise StatementError(f'There is no column called "{column}"')
    if mapping.amount is None and mapping.debit is None:
        raise StatementError("Choose the amount column (or the debit column)")

    learned = learned_categories(db, user_id)
    date_i, text_i = header.index(mapping.date), header.index(mapping.description)
    parsed: list[tuple[int, date, str, float]] = []
    errors: list[str] = []
    skipped_income = 0
    for number, row in enumerate(rows, start=2):        # line 1 is the header
        try:
            spent_on = parse_date(row[date_i], mapping.date_format)
            amount = spending_amount(row, header, mapping)
        except (ValueError, IndexError):
            errors.append(f"Row {number}: could not read the date or amount")
            continue
        if amount is None:
            skipped_income += 1
            continue
        text = (row[text_i] if text_i < len(row) else "").strip()[:100] or "Bank transaction"
        parsed.append((number, spent_on, text, round(amount, 2)))

    seen = (existing_keys(db, user_id, min(p[1] for p in parsed), max(p[1] for p in parsed))
            if parsed else set())
    result = []
    for number, spent_on, text, amount in parsed:
        category, source = suggest_category(text, learned)
        result.append(ImportRow(
            line=number, spent_on=spent_on, description=text, amount=amount,
            category=category, category_source=source,
            duplicate=(spent_on, amount, text.lower()) in seen,
        ))
    return ImportPreview(columns=header, mapping=mapping, rows=result,
                         skipped_income=skipped_income, errors=errors[:20])


def commit(db: Session, user_id: int, items: list) -> int:
    """Save the rows the user ticked, all in one transaction."""
    db.add_all([Expense(user_id=user_id, amount=item.amount, category=item.category,
                        description=item.description, spent_on=item.spent_on,
                        account_id=item.account_id) for item in items])
    db.commit()
    return len(items)
