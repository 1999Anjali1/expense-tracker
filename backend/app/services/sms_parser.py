"""Read a bank SMS from anywhere: is it a payment, how much, in which currency, where, when?

Pure functions (no database), so every bank format is easy to test. One general reader instead
of one pattern per bank, because banks change their wording often:

1. Not spending: one-time passwords, declined payments, card bill payments, adverts -> ignored.
2. The amount: every "currency + number" (QAR 20.12, ₹500, Ksh1,000.00, 1.234,56 €, ر.س 25)
   after balances, limits and fees are taken out; one next to "amount"/"spent"/"مبلغ" wins.
3. What happened, from words in English, Arabic, French, Spanish, Portuguese, Indonesian,
   Turkish and German: refund, cash withdrawal, payment (money out) or money received.
4. The shop from a labelled line ("Merchant:", "لدى:", "Desc:") or a word like "at", "to",
   "chez", "em"; UPI addresses (shop@bank) and M-Pesa phone numbers are cleaned off.
5. The card, the date (19-Dec-26, Dec 19 2026, 19/12/2026, 2026-12-19, 19 déc.) and the time.

Currencies and number styles live in world_money.py.
"""
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal

from app.services.world_money import CURRENCY, NUMBER, currency_of, to_number

Kind = Literal["payment", "refund", "income", "withdrawal", "ignored", "unclear"]


@dataclass
class ParsedSms:
    kind: Kind
    amount: float | None = None
    currency: str | None = None
    merchant: str | None = None
    card_last4: str | None = None
    paid_at: datetime | None = None   # from the SMS (bank's local time); None if it has no date
    reason: str = ""                  # why it was ignored, or what is unclear


def _words(*parts: str) -> re.Pattern[str]:
    """Whole words or phrases, any case: _words("paid", "sent to")."""
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.I)


# ---------- What the message is about ----------

_OTP = _words(
    r"otp", r"one[- ]time (?:password|pin|code)", r"verification code", r"passcode",
    r"do not share", r"never share", r"security code", r"auth(?:entication|orization)? code",
    r"رمز التحقق", r"رمز التفعيل", r"كلمة (?:المرور|السر) لمرة واحدة", r"لا تشارك", r"رمز الدخول",
    r"code de (?:vérification|confirmation|sécurité)", r"ne (?:le )?communiquez",
    r"código de (?:verificación|verificação|seguridad|segurança|confirmación)", r"clave dinámica",
    r"no (?:lo )?compartas", r"não compartilhe", r"kode (?:otp|verifikasi)", r"jangan berikan",
    r"doğrulama kodu", r"tek kullanımlık", r"bestätigungscode", r"tan\b")
_FAILED = _words(
    r"declined", r"failed", r"unsuccessful", r"not successful", r"rejected",
    r"insufficient (?:funds?|balance)", r"could not be (?:processed|completed)",
    r"مرفوضة", r"تم رفض", r"رفض", r"غير ناجحة", r"فشلت?", r"لم تتم", r"رصيد غير كاف",
    r"refusée?", r"échouée?", r"rechazada", r"denegada", r"recusada", r"negada", r"não aprovada",
    r"ditolak", r"gagal", r"reddedildi", r"başarısız", r"abgelehnt")
# Paying your own card bill moves money between your accounts: not spending, not income
_CARD_BILL = _words(
    r"payment (?:of .{0,30}?)?(?:has been |was )?received", r"thank you for (?:your )?payment",
    r"received your payment", r"payment towards your (?:credit )?card", r"card payment received",
    r"تم استلام (?:دفعة|سداد)", r"سداد بطاقة")
_ADVERT = _words(
    r"offer", r"promo(?:tion)?", r"congratulations", r"apply now", r"win", r"exclusive deal",
    r"discount", r"t&c", r"cashback offer", r"pre-?approved", r"loan of up to",
    r"عرض", r"خصم حصري", r"مبروك", r"اربح", r"offre", r"oferta", r"promoção", r"diskon")
_REFUND = _words(
    r"refund(?:ed)?", r"revers(?:al|ed)", r"chargeback", r"credited to your card",
    r"استرداد", r"استرجاع", r"مسترد", r"عكس عملية", r"remboursement", r"remboursé",
    r"reembolso", r"devoluci[oó]n", r"estorno", r"estornad[ao]", r"pengembalian dana",
    r"iade", r"rückerstattung", r"gutschrift")
_WITHDRAWAL = _words(
    r"atm", r"cash withdrawal", r"withdrawn", r"withdrawal", r"cash wdl", r"wdl",
    r"سحب(?: نقدي)?", r"صراف", r"retrait", r"dab", r"gab", r"retiro", r"cajero", r"saque",
    r"tarik tunai", r"penarikan", r"para çekme", r"nakit çekim", r"bargeld", r"abhebung",
    r"geldautomat")
_PAYMENT = _words(
    r"was used for", r"used for", r"purchase", r"spent", r"spend", r"debited", r"a debit",
    r"debit (?:of|by|for)", r"debit\s*:", r"you made a", r"transaction with", r"charge",
    r"dr\.? (?:by|for)",
    r"deducted", r"charged", r"charge of", r"paid", r"payment of", r"payment to",
    r"transaction of", r"txn of", r"transaction at", r"pos", r"e-?com", r"sent to",
    r"transferred to", r"transfer to", r"bought", r"withdrawn from your account",
    r"شراء", r"مشتريات", r"خصم", r"تم خصم", r"دفع", r"سداد", r"مدفوعات", r"حوالة صادرة",
    r"تحويل(?: صادر)?", r"عملية شراء", r"paiement", r"achat", r"débit(?:é|ée)?", r"prélèvement",
    r"compra", r"cargo", r"pago", r"consumo", r"no débito", r"pagamento", r"pix enviado",
    r"transferência enviada", r"pembelian", r"pembayaran", r"transaksi", r"harcama",
    r"alışveriş", r"ödeme", r"zahlung", r"kartenzahlung", r"umsatz", r"abgebucht", r"belastet")
_INCOME = _words(
    r"credited", r"credit\s*:", r"received", r"deposited", r"deposit", r"incoming", r"salary",
    r"inward",
    r"you have received", r"has been added to your", r"إيداع", r"حوالة واردة", r"تم إيداع",
    r"راتب", r"تم استلام", r"وارد", r"crédité", r"reçu", r"virement reçu", r"abono",
    r"depósito", r"recibiste", r"transferencia recibida", r"recebid[ao]", r"pix recebido",
    r"dana masuk", r"diterima", r"gelen", r"eingang", r"gutgeschrieben")
# GTBank style flags: "Amt: NGN5,000.00 DR" / "CR"
_DR = re.compile(r"(?<![\w.])DR(?![\w])")
_CR = re.compile(r"(?<![\w.])CR(?![\w.])(?!\s*limit)", re.I)

# Balances, limits and fees: taken out before looking for the amount. "Balance: QAR 1,109.75",
# "Avl Bal QAR 50.00", "Available Limit: QAR 4,938.36", "New M-PESA balance is Ksh500.00",
# "Transaction cost, Ksh7.00", "الرصيد المتاح: 1,200 ر.س", "Solde: 1 234,56 €"
_AMOUNT_ANY = rf"(?:(?:{CURRENCY})\s?[:.]?\s?-?{NUMBER}|-?{NUMBER}\s?(?:{CURRENCY})?)"
_BALANCE = re.compile(
    r"(?<!\w)(?:new\s+m-?pesa\s+balance(?:\s+is)?|amount you can transact[\w\s]*?is|"
    r"(?:available|avl|avail|current|closing|ledger|clear|total|net)?\.?\s*"
    r"(?:balance|bal|cr\.?\s*limit|credit\s+limit|limit|outstanding)|"
    r"transaction\s+cost|fees?|charges|vat|"
    r"(?:ال)?رصيد(?:ك)?(?:\s+(?:ال)?متاح|\s+الحالي)?|(?:ال)?متاح|(?:ال)?حد(?:\s+(?:ال)?متاح)?|"
    r"solde(?:\s+disponible)?|saldo(?:\s+disponible|\s+disponível|\s+atual)?|"
    r"limite(?:\s+dispon[ií]vel)?|bakiye(?:niz)?|kullanılabilir\s+limit|kontostand|"
    r"verfügbar)\.?"
    rf"\s*(?:is|est|es|é|ist|now)?\s*[:：=,]?\s*{_AMOUNT_ANY}",
    re.I)
_AMOUNT = re.compile(
    rf"(?P<c1>{CURRENCY})\s?[:.]?\s?(?P<n1>{NUMBER})|(?P<n2>{NUMBER})\s?(?P<c2>{CURRENCY})")
# Words just before the real amount
_AMOUNT_CUE = _words(
    r"amt", r"amount", r"for", r"of", r"debited(?: by| with)?", r"spent", r"paid", r"charged",
    r"purchase", r"credited(?: with)?", r"received", r"withdrawn", r"مبلغ", r"بمبلغ", r"قيمة",
    r"montant", r"monto", r"importe", r"valor(?: de)?", r"no valor de", r"tutar", r"tutarında",
    r"jumlah", r"nominal", r"sebesar", r"betrag", r"über")
# A number after "Amt:" / "Amount" with no currency: the user's own currency
_PLAIN_AMOUNT = re.compile(rf"\b(?:amt|amount|(?:debited|credited|dr|cr)\.? (?:by|with|for)|"
                           rf"مبلغ|montant|monto|valor)\s*[:：]?\s*({NUMBER})",
                           re.I)

# ---------- Card, shop and time ----------

_CARD = re.compile(
    r"(?:(?<!\w)(?:card|carte|tarjeta|cartão|kart|karte|بطاقة|a/c|acct?|account|ac)\b[^\d\n]{0,25}?"
    r"(?:\*+\s?|[xX]{2,}|ending (?:with |in )?|ends? (?:with |in )?|no\.?\s*[xX*]+|"
    r"terminada en |final |finalizada? em |\d{0,6}[*xX]+\s?|:\s*\**|no\.?\s*|\s)|"
    r"المنتهية\s*(?:بـ?|في)?\s*|(?<![\d*])\*{2,}\s?|[xX]{2,}|ending (?:with |in )?)"
    r"\d*?(\d{3,4})\b(?![*xX])(?!\s?[:.]\d)",
    re.I)
_CBQ = re.compile(   # CBQ (Qatar), read word for word
    rf"was used for\s+(QAR|[A-Z]{{3}})\s?({NUMBER})\s+at\s+(.+?)"
    rf"\s+at\s+(\d{{1,2}}:\d{{2}})\s+(\d{{1,2}}-[A-Za-z]{{3}}-\d{{2,4}})")
_SHOP_LABEL = re.compile(
    r"^\s*(?:merchant(?: name)?|at|location|desc(?:ription)?|narration|details|info|payee|"
    r"beneficiary|to|place|shop|store|terminal|لدى|عند|التاجر|المتجر|اسم التاجر|الجهة|"
    r"المستفيد|إلى|commerçant|bénéficiaire|lieu|comercio|establecimiento|estabelecimento|"
    r"loja|lokasi|tempat|merchant|işyeri|üye işyeri|händler|empfänger|من)\s*[:：\-]\s*(.+?)\s*$",
    re.I)
_STOP = (r"(?=\s+(?:on|at|dated|date|ref|reference|using|with|via|for|has|have|was|is|thru|"
         r"through|by|from|le|el|em|no|na|pada|tarihinde|am|um|في|بتاريخ|بمبلغ|الساعة|يوم|"
         r"txn|upi|imps|neft|rrn|avl|bal|balance|new|transaction|not you|call|refno|ref\.?no|"
         r"por|pour|par|con|com|avec|mit|ile|sebesar|senilai|valor|el|la|ET|EST|PST|GMT|"
         r"credited|debited|deducted|to your)\b|"
         r"[,;|،\n]|\.(?=\s|$)|\s+\d{1,2}[-/:.]\d|\s+\+?\d{7,}|\s+0\d{2,}\*|$)")
_SHOP_AFTER = re.compile(
    r"(?<!\w)(?:at|@|paid to|sent to|transferred to|transfer to|payment to|to|from|with|"
    r"chez|auprès de|"
    r"en|em|di|bei|lädt|لدى|عند|إلى|لصالح)\s+(?:vpa\s+)?"
    r"(?!\d)([^\s,;:][^,;|،\n]{0,60}?)" + _STOP,
    re.I)
_NOT_A_SHOP = re.compile(
    r"^(?:your|you|card|account|a/?c|acct|a|an|mobile|phone|number|su|tu|sua|seu|la|el|"
    r"debit|credit|visa|master ?card|mada|rupay|amex|cheq|savings|current|bank|"
    r"le|línea|linea|efectivo|cuenta|conta|compte|rekening|hesabınız|ihre|ihr|بطاقتك|حسابك|"
    r"x+)(?!\w)|^(?:[A-Z]{3}\s?\d|\d|https?:)", re.I)
_UPI = re.compile(r"(?:vpa|upi)[\s:/-]*(?:[\w.-]*/)*([A-Za-z][\w.-]{1,40})@[A-Za-z]+", re.I)
_UPI_INFO = re.compile(
    r"(?:info|upi)[:\s/-]+(?:[A-Z0-9]+/){1,4}([A-Za-z][\w &.-]{1,40}?)(?=[/.,;]|$)", re.I)
_ICICI = re.compile(r";\s*([A-Za-z][\w .&'-]{1,40}?) credited\b", re.I)
_TIME = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?::\d{2})?\s*([AaPp]\.?[Mm]\.?)?(?!\d)")

_MONTH_WORDS = {
    # English, French, Spanish, Portuguese, German, Indonesian, Turkish (first letters, no accents)
    "jan": 1, "ene": 1, "oca": 1, "janv": 1,
    "feb": 2, "fev": 2, "fevr": 2, "sub": 2,
    "mar": 3, "mrz": 3, "maer": 3, "mae": 3,
    "apr": 4, "avr": 4, "abr": 4, "nis": 4,
    "may": 5, "mai": 5, "mei": 5,
    "jun": 6, "juin": 6, "haz": 6,
    "jul": 7, "juil": 7, "tem": 7,
    "aug": 8, "aou": 8, "ago": 8, "agu": 8, "ags": 8,
    "sep": 9, "set": 9, "sept": 9, "eyl": 9,
    "oct": 10, "okt": 10, "out": 10, "eki": 10,
    "nov": 11, "kas": 11,
    "dec": 12, "dic": 12, "dez": 12, "des": 12, "ara": 12,
}
_MON = r"[A-Za-zÀ-ÿ]{3,9}\.?"
_DATES = [
    (re.compile(rf"\b(\d{{1,2}})[-\s]?({_MON})[-\s,]?\s?(\d{{4}}|\d{{2}})?(?!\d)"), "d_mon_y"),
    (re.compile(rf"\b({_MON})\s(\d{{1,2}}),?\s(\d{{4}})\b"), "mon_d_y"),
    (re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b"), "numeric"),
    (re.compile(r"(?<![\d/.:-])(\d{1,2})/(\d{1,2})(?![\d/.:])"), "numeric_no_year"),
]

# Company endings that only make the shop name longer: "Talabat QFC LLC" -> "Talabat"
_LEGAL = re.compile(
    r"(?:[\s,.-]+(?:qfc|llc|l\.l\.c|w\.?l\.?l|qpsc|q\.p\.s\.c|qsc|spc|co|company|ltd|limited|"
    r"pvt|private|inc|corp|gmbh|s\.?a\.?|sarl|sas|ltda|pt|tbk|bhd|sdn|plc|fze|fzco|fzc|"
    r"trading|est|establishment|doha|qatar|qa|uae|ksa|india|in|ke|ng))+\.?$", re.I)


def parse(text: str, home: str | None = None, today: date | None = None) -> ParsedSms:
    """Read one bank SMS. `home` is the user's currency: it settles shared signs ("$", "Rs")
    and is used when an amount has no currency at all."""
    text = _normal_digits(text)
    flat = " ".join(text.split())          # one line: banks break lines anywhere
    if not flat:
        return ParsedSms("ignored", reason="Empty message")
    if _OTP.search(flat):
        return ParsedSms("ignored", reason="One-time password")
    # "Reversal of INR 150 credited for failed txn" is money back, not a failed payment
    money_back = _REFUND.search(flat) and _INCOME.search(flat)
    if _FAILED.search(flat) and not money_back:
        return ParsedSms("ignored", reason="Declined or failed payment")
    if _CARD_BILL.search(flat):
        return ParsedSms("ignored", reason="Card bill payment (money between your own accounts)")

    card = _card(flat)
    cbq = _CBQ.search(flat)
    if cbq:                                  # the CBQ format: read every field exactly
        code, number, shop, hhmm, day = cbq.groups()
        return ParsedSms("payment", to_number(number, code), code, clean_merchant(shop), card,
                         _join(_date(day, code, today), _clock(hhmm)))

    found = _amount(flat, home)
    if found is None:
        reason = "Advertisement" if _ADVERT.search(flat) else "No amount in the message"
        return ParsedSms("ignored", reason=reason)
    amount, currency = found
    spending = _PAYMENT.search(flat) or _DR.search(flat)
    receiving = _INCOME.search(flat) or _CR.search(flat)
    if _ADVERT.search(flat) and not (spending or receiving):
        return ParsedSms("ignored", reason="Advertisement")

    shop = _merchant(text, flat)
    when = _when(flat, currency, today)
    if _REFUND.search(flat):
        kind: Kind = "refund"
    elif _WITHDRAWAL.search(flat) and not _CR.search(flat):
        kind = "withdrawal"
    elif spending and not _money_in_first(flat):
        kind = "payment"
    elif receiving:
        kind = "income"
    elif spending:
        kind = "payment"
    else:
        return ParsedSms("unclear", amount, currency, shop, card, when,
                         reason="Could not tell if this is a payment")
    return ParsedSms(kind, amount, currency, shop, card, when)


def _money_in_first(flat: str) -> bool:
    """'credited ... debited' and 'debited ... credited' both exist: the SMS is about money
    coming in when an income word comes first and no clear spending word comes before it
    ("Rs 500 credited to a/c ... by UPI from Ravi; not you? report as debit")."""
    money_in = _INCOME.search(flat)
    money_out = _PAYMENT.search(flat) or _DR.search(flat)
    if not money_in or not money_out:
        return False
    if re.search(r"credited\.?\s*(?:upi|imps|neft|\.|$)", flat[money_in.start():money_in.end() + 8],
                 re.I) and money_out.start() < money_in.start():
        return False      # ICICI: "debited for Rs 598.10 ...; Dominos Pizza credited."
    return money_in.start() < money_out.start()


def clean_merchant(name: str) -> str:
    """'TALABAT QFC LLC' -> 'Talabat'. Keeps the name readable; never returns empty."""
    name = " ".join(name.split()).strip(" .,-*:")
    name = _without_card_network_parts(name)
    name = re.sub(r"\s+\+?\d[\d*\s]{6,}$", "", name)          # M-Pesa: "JOHN DOE 0712345678"
    name = re.sub(r"\s+0\d{2,}\*+\d+$", "", name)              # masked: "0722***000"
    name = re.sub(r"\s+(?:till|paybill|acc(?:ount)?)(?:\s+no\.?)?\s*\S*$", "", name, flags=re.I)
    name = re.sub(r"^(?:(?:pos|ecom|e-com|purchase|pur|trf|transfer|nfs|ach|vps|nip|fip|upi)"
                  r"[\s/-]+)+(?:at|from|frm|to)?\s*", "", name, flags=re.I)
    short = _LEGAL.sub("", name).strip(" .,-") or name
    short = _whole_last_word(short)
    if short.isupper() or short.islower():
        # ALL CAPS from the bank: "CARREFOUR CITY" -> "Carrefour City", but keep "ATM", "QNB",
        # "KFC"; each part of "BASKIN ROBBINS-LULU" too -> "Baskin Robbins-Lulu"
        short = " ".join(word if _initials(word)
                         else "-".join(part.capitalize() for part in word.split("-"))
                         for word in short.split())
    return short[:100]


def _initials(word: str) -> bool:
    """KFC, QNB, SM, H&M, ATM stay in capitals; PAY, DOE, PAO become Pay, Doe, Pao."""
    return word.isupper() and len(word) <= 4 and (
        not re.search(r"[AEIOU]", word) or word in {"ATM", "UAE", "USA", "ADCB", "NBK", "IKEA"}
        or "&" in word)


# Payment companies put their name before a "*": "PAYPAL *NETFLIX" is Netflix
_PAID_THROUGH = {"paypal", "sq", "sp", "google", "gpay", "apple", "amzn", "fs", "2co",
                 "razorpay", "rzp", "payu", "paytm", "stripe", "dlocal", "ebanx", "pp"}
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
    if len(words) > 1 and len(last) >= 5 and last.isalpha() and last.lower() != "super":
        for word in _CUT_WORDS:
            if word.startswith(last.lower()) and word != last.lower():
                words[-1] = word.upper() if last.isupper() else word.capitalize()
                break
    return " ".join(words)


def mask(text: str) -> str:
    """The SMS as stored: card and account numbers and the balance are hidden."""
    text = _BALANCE.sub(lambda m: m.group().split(":")[0].rstrip() + ": •••"
                        if ":" in m.group() else "Balance: •••", text)
    text = re.sub(r"\b\d{8,19}\b", lambda m: "•••" + m.group()[-4:], text)   # long numbers
    return text.strip()[:1000]


def mask_code(text: str) -> str:
    """A one-time password SMS: the code itself is never stored (amounts stay readable)."""
    return re.sub(r"(?<![\d.,])(?:\d{4,8}|\d{3}[- ]\d{3})(?![.,]?\d)", "•••", text)


# ---------- helpers ----------

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")


def _normal_digits(text: str) -> str:
    """Arabic and Persian digits (٢٥٫٥٠) -> 25.50, so every number reads the same way."""
    return text.translate(_DIGITS)


def _amount(flat: str, home: str | None) -> tuple[float, str] | None:
    clean = _BALANCE.sub(" ", flat)
    found: list[tuple[int, float, str]] = []
    for match in _AMOUNT.finditer(clean):
        token = match.group("c1") or match.group("c2")
        currency = currency_of(token, home)
        value = to_number(match.group("n1") or match.group("n2"), currency)
        if value:
            found.append((match.start(), value, currency))
    if found:
        for start, value, currency in found:          # the one right after "amount", "spent"…
            cue = _AMOUNT_CUE.search(clean[max(0, start - 18):start])
            if cue:
                return value, currency
        return found[0][1], found[0][2]
    plain = _PLAIN_AMOUNT.search(clean)
    if plain and home:
        value = to_number(plain.group(1), home)
        if value:
            return value, home
    return None


def _card(text: str) -> str | None:
    match = _CARD.search(text)
    return match.group(1) if match else None


def _merchant(text: str, flat: str) -> str | None:
    lines = [line for line in text.splitlines() if line.strip()]
    for line in lines:                                   # "Merchant: X", "لدى: X", "Desc: X"
        labelled = _SHOP_LABEL.match(_BALANCE.sub(" ", line))
        if labelled:
            value = labelled.group(1)
            inner = _SHOP_AFTER.search(value)             # "Desc: POS PURCHASE AT SHOPRITE"
            if inner and re.search(r"(?:\bat\b|@)", value, re.I):
                value = inner.group(1)
            name = _shop_name(value)
            if name:
                return name
    flat = _BALANCE.sub(" ", flat)
    for pattern in (_ICICI, _UPI, _UPI_INFO):
        match = pattern.search(flat)
        if match and not _NOT_A_SHOP.match(match.group(1)):
            return clean_merchant(re.sub(r"[._-]+", " ", match.group(1))
                                  if pattern is _UPI else match.group(1))
    position = 0
    while (match := _SHOP_AFTER.search(flat, position)) is not None:
        name = _shop_name(match.group(1))
        if name:
            return name
        position = match.start(1)            # "from cheq a/c ..123 @ CHECKERS": try "@" next
    return None


def _shop_name(value: str) -> str | None:
    value = value.strip(" .:-")
    if (not value or _NOT_A_SHOP.match(value) or re.fullmatch(r"[\d\s/:.-]+", value)
            or re.fullmatch(rf"(?:{CURRENCY})\s?{NUMBER}.*", value)):
        return None
    value = re.sub(r"@[A-Za-z]+$", "", value)            # UPI address: "swiggy@icici" -> swiggy
    return clean_merchant(value) or None


def _month(word: str) -> int | None:
    plain = unicodedata.normalize("NFKD", word.lower().rstrip(".")).encode("ascii", "ignore")
    key = plain.decode()
    if key.startswith(("desc", "mart ", "sets", "marks")):     # "Desc:", not December
        return None
    return _MONTH_WORDS.get(key[:4]) or _MONTH_WORDS.get(key[:3])


def _date(text: str, currency: str | None = None, today: date | None = None) -> date | None:
    today = today or date.today()
    for pattern, style in _DATES:
        for match in pattern.finditer(text):
            try:
                found = _read_date(match.groups(), style, currency, today)
            except ValueError:          # e.g. 31-02 or day 0: not a date, keep looking
                continue
            if found is not None:
                return found
    return None


def _read_date(parts: tuple[str | None, ...], style: str, currency: str | None,
               today: date) -> date | None:
    if style == "d_mon_y":
        day, word, year = parts
        month = _month(word or "")
        if not month or not day:
            return None
        return _with_year(int(day), month, year, today)
    if style == "mon_d_y":
        word, day, year = parts
        month = _month(word or "")
        return date(_year(year or ""), month, int(day or 0)) if month else None
    if style == "ymd":
        return date(int(parts[0] or 0), int(parts[1] or 0), int(parts[2] or 0))
    a, b = int(parts[0] or 0), int(parts[1] or 0)
    # Day first, as almost everywhere; month first when it can only be that, or in US dollars
    month_first = b > 12 or (currency == "USD" and a <= 12)
    the_day, the_month = (b, a) if month_first else (a, b)
    if style == "numeric":
        return date(_year(parts[2] or ""), the_month, the_day)
    if the_month > 12 or the_day > 31:
        return None
    return _with_year(the_day, the_month, None, today)


def _with_year(day: int, month: int, year: str | None, today: date) -> date:
    if year:
        return date(_year(year), month, day)
    found = date(today.year, month, day)        # "22-Dec" with no year: the last one that passed
    return found if found <= today + timedelta(days=1) else date(today.year - 1, month, day)


def _year(text: str) -> int:
    year = int(text)
    return 2000 + year if year < 100 else year


def _clock(text: str) -> time | None:
    for match in _TIME.finditer(text):      # the first real time ("2026-12-25:14:05" -> 14:05)
        hour, minute = int(match.group(1)), int(match.group(2))
        half = (match.group(3) or "").lower().replace(".", "")
        if half == "pm" and hour < 12:
            hour += 12
        elif half == "am" and hour == 12:
            hour = 0
        if hour < 24 and minute < 60:
            return time(hour, minute)
    return None


def _join(day: date | None, clock: time | None) -> datetime | None:
    if day is None:
        return None
    return datetime.combine(day, clock or time(0, 0))


def _when(text: str, currency: str | None, today: date | None) -> datetime | None:
    text = re.sub(r"(\d{2,4}[-/]\d{1,2}[-/]\d{1,4}):(?=\d)", r"\1 ", text)   # "2026-12-25:14:05"
    return _join(_date(text, currency, today), _clock(text))


# ---------- category from the shop name ----------

# Built-in guesses; what the user corrects is remembered per user (and wins over these).
MERCHANT_CATEGORIES: list[tuple[str, str]] = [
    (r"talabat|snoonu|carrefour|lulu|monoprix|al ?meera|rafeeq|deliveroo|keeta|kfc|mcdonald|"
     r"burger|pizza|domino|subway|starbucks|tim hortons|dunkin|costa|karak|restaurant|"
     r"restaurante|cafe|café|coffee|bakery|supermarket|supermercado|hypermarket|grocery|"
     r"family food|uber ?eats|swiggy|zomato|blinkit|zepto|instamart|bigbasket|dmart|"
     r"big bazaar|reliance fresh|foodpanda|grabfood|gofood|jollibee|doordash|just eat|glovo|"
     r"rappi|ifood|hungerstation|jahez|mrsool|noon food|careem food|tesco|sainsbury|asda|"
     r"aldi|lidl|spar|shoprite|naivas|quickmart|carrefour|7-eleven|familymart|lawson|oxxo|"
     r"alfamart|indomaret|panda|othaim|danube|tamimi|spinneys|choithrams|waitrose|"
     r"whole foods|kroger|safeway|pick n pay|checkers|woolworths|coles|migros|baskin|"
     r"haldiram|chai|bistro|diner|grill|kitchen|food|mart\b", "Food"),
    (r"karwa|uber|careem|woqod|petrol|fuel|metro|mowasalat|parking|taxi|limo|ola\b|rapido|"
     r"bolt|grab|gojek|lyft|didi|cabify|indrive|shell|bp\b|esso|total ?energies|chevron|"
     r"exxon|caltex|petronas|pertamina|indian oil|iocl|bharat petroleum|hpcl|adnoc|enoc|"
     r"aldrees|toll|fastag|salik|darb|oyster|tfl|irctc|railway|airlines|airways|"
     r"emirates|qatar airways|indigo|ryanair|easyjet", "Transport"),
    (r"ooredoo|vodafone|kahramaa|netflix|spotify|osn|shahid|apple\.com|google|icloud|"
     r"youtube|disney|hotstar|prime video|microsoft|adobe|airtel|jio|bsnl|safaricom|mtn|"
     r"glo\b|etisalat|e&|\bdu\b|stc|mobily|zain|orange|telkomsel|verizon|at&t|t-mobile|"
     r"comcast|electricity|dewa|sewa|kplc|tneb|bescom|water|gas bill|internet|broadband|"
     r"insurance|rent|school|tuition|university|college", "Bills"),
    (r"amazon|noon|ikea|lc ?waikiki|centrepoint|h&m|zara|shein|jarir|virgin|max fashion|"
     r"splash|home ?centre|sharaf|lulu online|flipkart|myntra|meesho|ajio|nykaa|namshi|temu|"
     r"aliexpress|ebay|walmart|target|costco|uniqlo|primark|decathlon|jumia|takealot|"
     r"lazada|shopee|tokopedia|mercado ?libre|magalu|extra|croma|reliance digital|"
     r"best buy|argos|mall|store|shop|boutique", "Shopping"),
    (r"pharmacy|farmacia|farmácia|pharmacie|apotheke|eczane|apotek|hospital|clinic|hamad|"
     r"aster|sidra|wellcare|al ?ahli|medical|dental|optic|apollo|medplus|1mg|pharmeasy|"
     r"boots|walgreens|cvs|nahdi|al ?dawaa|diagnostic|laboratory|lab\b", "Health"),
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
