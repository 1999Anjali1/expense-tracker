"""Money words of the world: currency codes, symbols and local names, and how numbers are written.

Used by the bank SMS reader (and the list of currencies a user can choose). Plain data and two
small helpers, so a new country is one line here plus a test.
"""
import re

# Every currency in use today (ISO 4217). The Gulf and the most used come first: that is the
# order of the currency list in Settings.
FIRST = ("QAR", "AED", "SAR", "KWD", "BHD", "OMR", "INR", "USD", "EUR", "GBP")
OTHERS = (
    "AFN", "ALL", "AMD", "ANG", "AOA", "ARS", "AUD", "AWG", "AZN", "BAM", "BBD", "BDT", "BGN",
    "BIF", "BMD", "BND", "BOB", "BRL", "BSD", "BTN", "BWP", "BYN", "BZD", "CAD", "CDF", "CHF",
    "CLP", "CNY", "COP", "CRC", "CUP", "CVE", "CZK", "DJF", "DKK", "DOP", "DZD", "EGP", "ERN",
    "ETB", "FJD", "FKP", "GEL", "GHS", "GIP", "GMD", "GNF", "GTQ", "GYD", "HKD", "HNL", "HTG",
    "HUF", "IDR", "ILS", "IQD", "IRR", "ISK", "JMD", "JOD", "JPY", "KES", "KGS", "KHR", "KMF",
    "KPW", "KRW", "KYD", "KZT", "LAK", "LBP", "LKR", "LRD", "LSL", "LYD", "MAD", "MDL", "MGA",
    "MKD", "MMK", "MNT", "MOP", "MRU", "MUR", "MVR", "MWK", "MXN", "MYR", "MZN", "NAD", "NGN",
    "NIO", "NOK", "NPR", "NZD", "PAB", "PEN", "PGK", "PHP", "PKR", "PLN", "PYG", "RON", "RSD",
    "RUB", "RWF", "SBD", "SCR", "SDG", "SEK", "SGD", "SHP", "SLE", "SOS", "SRD", "SSP", "STN",
    "SYP", "SZL", "THB", "TJS", "TMT", "TND", "TOP", "TRY", "TTD", "TWD", "TZS", "UAH", "UGX",
    "UYU", "UZS", "VES", "VND", "VUV", "WST", "XAF", "XCD", "XOF", "XPF", "YER", "ZAR", "ZMW",
    "ZWG",
)
ALL_CURRENCIES: tuple[str, ...] = FIRST + OTHERS
KNOWN = frozenset(ALL_CURRENCIES)

# Codes that are also everyday English words: only taken next to a number AND in capitals,
# and never alone in a sentence like "TOP 10" (they still work as the user's own currency).
_WORD_LIKE = {"ALL", "TOP", "CUP", "PEN", "BOB", "SOS", "ANG", "MOP", "AWG", "BAM"}

# Written with 3 decimals: "KWD 1.250" is one dinar and a quarter, not 1,250
THREE_DECIMALS = {"KWD", "BHD", "OMR", "JOD", "TND", "LYD", "IQD"}
# Usually written without decimals: "Rp 150.000" and "IDR 150,000" are 150 thousand
NO_DECIMALS = {"IDR", "VND", "KRW", "JPY", "CLP", "PYG", "UGX", "ISK", "COP", "IRR", "LBP",
               "XOF", "XAF", "RWF", "GNF", "KMF", "MGA", "LAK", "MMK", "UZS", "HUF", "TZS"}

# Symbols and local names -> currency. When a sign is shared (Rs, $, kr, ريال), the user's own
# currency wins if it is one of the alternatives: "$" is pesos for a user in Mexico.
# Longer signs first (US$ before $).
_SIGNS: list[tuple[str, str, frozenset[str]]] = [
    (r"US\$", "USD", frozenset()),
    (r"AU?\$", "AUD", frozenset()),
    (r"CA?\$", "CAD", frozenset()),
    (r"NZ\$", "NZD", frozenset()),
    (r"HK\$", "HKD", frozenset()),
    (r"SG?\$", "SGD", frozenset()),
    (r"NT\$", "TWD", frozenset()),
    (r"MX\$", "MXN", frozenset()),
    (r"R\$", "BRL", frozenset()),
    (r"GH(?:₵|¢|S)", "GHS", frozenset()),
    (r"\$", "USD", frozenset({"CAD", "AUD", "NZD", "SGD", "HKD", "MXN", "COP", "ARS", "CLP",
                              "TWD", "JMD", "TTD", "BSD", "BBD", "FJD", "LRD", "NAD", "UYU",
                              "DOP", "BND", "XCD", "KYD", "BZD", "GYD", "SRD", "SBD"})),
    (r"£", "GBP", frozenset({"EGP", "GIP", "FKP", "SHP"})),
    (r"€", "EUR", frozenset()),
    (r"[¥￥]", "JPY", frozenset({"CNY"})),
    (r"₹", "INR", frozenset()),
    (r"Rs\.?|INR\.", "INR", frozenset({"PKR", "LKR", "NPR", "MUR", "SCR"})),
    (r"₨", "PKR", frozenset({"LKR", "NPR", "INR", "MUR", "SCR"})),
    (r"৳|Tk\.?", "BDT", frozenset()),
    (r"₦", "NGN", frozenset()),
    (r"K[Ss]hs?\.?", "KES", frozenset()),
    (r"US[Hh]s?\.?", "UGX", frozenset()),
    (r"T[Ss][Hh]s?\.?", "TZS", frozenset()),
    (r"₵", "GHS", frozenset()),
    (r"RM", "MYR", frozenset()),
    (r"Rp\.?", "IDR", frozenset()),
    (r"₱|Php", "PHP", frozenset()),
    (r"฿", "THB", frozenset()),
    (r"₫", "VND", frozenset()),
    (r"₩", "KRW", frozenset()),
    (r"₺|TL", "TRY", frozenset()),
    (r"zł", "PLN", frozenset()),
    (r"Kč", "CZK", frozenset()),
    (r"Ft", "HUF", frozenset()),
    (r"lei", "RON", frozenset()),
    (r"₴|грн", "UAH", frozenset()),
    (r"₽|руб\.?", "RUB", frozenset()),
    (r"₪", "ILS", frozenset()),
    (r"₸", "KZT", frozenset()),
    (r"₾", "GEL", frozenset()),
    (r"kr\.?", "SEK", frozenset({"NOK", "DKK", "ISK"})),
    (r"S\.?R\.?", "SAR", frozenset()),
    (r"QR", "QAR", frozenset()),
    (r"KD", "KWD", frozenset()),
    (r"BD", "BHD", frozenset()),
    (r"JD", "JOD", frozenset()),
    (r"Dhs?\.?|DH", "AED", frozenset({"MAD"})),
    (r"L\.?E\.?|E£", "EGP", frozenset()),
    # Arabic
    (r"ر\.?\s?س\.?|ريال سعودي", "SAR", frozenset()),
    (r"ر\.?\s?ق\.?|ريال قطري", "QAR", frozenset()),
    (r"ر\.?\s?ع\.?|ريال عماني", "OMR", frozenset()),
    (r"ريال|ريالا|ريالات", "SAR", frozenset({"QAR", "OMR", "YER"})),
    (r"د\.?\s?إ\.?|درهم إماراتي", "AED", frozenset()),
    (r"درهم|دراهم", "AED", frozenset({"MAD"})),
    (r"د\.?\s?ك\.?|دينار كويتي", "KWD", frozenset()),
    (r"د\.?\s?ب\.?|دينار بحريني", "BHD", frozenset()),
    (r"د\.?\s?أ\.?|دينار أردني", "JOD", frozenset()),
    (r"دينار عراقي|د\.?\s?ع\.?", "IQD", frozenset()),
    (r"دينار|دنانير", "KWD", frozenset({"BHD", "JOD", "IQD", "LYD", "TND", "DZD"})),
    (r"ج\.?\s?م\.?|جنيه", "EGP", frozenset({"SDG"})),
    (r"ل\.?\s?ل\.?|ليرة", "LBP", frozenset({"SYP", "TRY"})),
]

_CODE_TOKEN = "|".join(sorted(KNOWN - _WORD_LIKE, key=len, reverse=True))
_SIGN_TOKEN = "|".join(f"(?:{sign})" for sign, _, _ in _SIGNS)
_SIGN_PATTERNS = [(re.compile(rf"^(?:{sign})$"), code, alternatives)
                  for sign, code, alternatives in _SIGNS]

# One currency token: a code in capitals ("QAR", also "qar" for the common ones), or a sign
CURRENCY = (rf"(?<![A-Za-z])(?:{_CODE_TOKEN}|(?i:{'|'.join(FIRST)}|kes|ngn|ksh|myr|idr|php))"
            rf"(?![A-Za-z])|{_SIGN_TOKEN}")

# A number as banks write it: 1234.56  1,234.56  1.234,56  1,23,456.78  1 234,56  12,50
NUMBER = r"(?:\d{1,3}(?:[,.\u00a0\u202f'’]\d{2,3})+(?:[.,]\d{1,3})?|\d+(?:[.,]\d{1,3})?)(?!\d)"


def currency_of(token: str, home: str | None = None) -> str:
    """'Rs.' -> INR (or PKR for a user in Pakistan), '$' -> USD (or MXN in Mexico), 'qar' -> QAR."""
    token = token.strip()
    if token.upper() in KNOWN and re.fullmatch(r"[A-Za-z]{3}", token):
        code = token.upper()
        return "KES" if code == "KSH" else code
    if token.lower() == "ksh":
        return "KES"
    for pattern, code, alternatives in _SIGN_PATTERNS:
        if pattern.match(token):
            return home if home in alternatives else code
    return home or "USD"


def to_number(text: str, currency: str | None = None) -> float | None:
    """'1.234,56' -> 1234.56, '1,23,456' -> 123456, 'KWD 1.250' -> 1.25, 'Rp 150.000' -> 150000."""
    text = re.sub(r"[\u00a0\u202f'’ ]", "", text)
    if "," in text and "." in text:
        decimal = "," if text.rfind(",") > text.rfind(".") else "."
        text = text.replace("." if decimal == "," else ",", "").replace(decimal, ".")
    elif "," in text or "." in text:
        sep = "," if "," in text else "."
        parts = text.split(sep)
        last = parts[-1]
        if len(parts) > 2:                                   # 1,234,567 or 1.234.567
            text = "".join(parts)
        elif len(last) == 3 and not (sep == "." and currency in THREE_DECIMALS):
            text = "".join(parts)                            # 1,234 / 150.000
        elif currency in NO_DECIMALS and len(last) == 3:
            text = "".join(parts)
        else:
            text = parts[0] + "." + last                     # 12,50 / 20.12 / KWD 1.250
    try:
        value = float(text)
    except ValueError:
        return None
    return round(value, 3 if currency in THREE_DECIMALS else 2)
