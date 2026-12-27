"""Bank SMS from around the world: one realistic message per bank style.

Each row: where it is from, the SMS, the user's own currency, and what must be read from it.
Names, numbers and balances are made up; the wording follows each bank's real format.
A new country or bank = one more row here.
"""
from datetime import date, datetime

import pytest

from app.services.sms_parser import guess_category, parse

TODAY = date(2026, 12, 26)

WORLD = [
    # ---------- Gulf ----------
    ("Qatar CBQ debit",
     "Debit Card **0286\nwas used for QAR 20.12\nat Talabat QFC LLC\nat 18:14\n19-Dec-26\n"
     "Balance: QAR 1,109.75\nEnquiry 44490000",
     "QAR", "payment", 20.12, "QAR", "Talabat", "0286", datetime(2026, 12, 19, 18, 14)),
    ("Qatar QNB",
     "Your QNB Card ending with 4521 was debited by QAR 85.00 at LULU HYPERMARKET on "
     "24/12/2026 19:40. Available balance QAR 3,210.40",
     "QAR", "payment", 85.0, "QAR", "Lulu Hypermarket", "4521", datetime(2026, 12, 24, 19, 40)),
    ("UAE Emirates NBD credit card",
     "Purchase of AED 45.00 with Credit Card ending 1234 at CARREFOUR, DUBAI. "
     "Avl Cr. Limit is AED 12,345.67",
     "AED", "payment", 45.0, "AED", "Carrefour", "1234", None),
    ("UAE in Dirhams written 'Dhs'",
     "Dhs 120.50 spent on your ADCB card XXXX9876 at NOON.COM on 23-Dec-2026",
     "AED", "payment", 120.5, "AED", "Noon.com", "9876", datetime(2026, 12, 23)),
    ("Saudi Al Rajhi (Arabic)",
     "شراء عبر نقاط البيع\nبطاقة:4567;مدى-ابل باي\nمبلغ:SAR 45.50\nلدى:BURGER KING\n"
     "في:25-12-26 21:30",
     "SAR", "payment", 45.5, "SAR", "Burger King", "4567", datetime(2026, 12, 25, 21, 30)),
    ("Saudi SNB (Arabic, riyal sign after the number)",
     "شراء إنترنت\nبطاقة ائتمانية: ****1234\nمن: AMAZON\nمبلغ: 120.00 ر.س\n"
     "في: 2026-12-25 14:22",
     "SAR", "payment", 120.0, "SAR", "Amazon", "1234", datetime(2026, 12, 25, 14, 22)),
    ("Saudi with Arabic digits",
     "شراء\nمبلغ: ٢٥٫٥٠ ريال\nلدى: هرفي\nفي: ٢٤/١٢/٢٠٢٦",
     "SAR", "payment", 25.5, "SAR", "هرفي", None, datetime(2026, 12, 24)),
    ("Kuwait NBK (3 decimals)",
     "KWD 12.500 spent on your NBK card ending 7788 at THE SULTAN CENTER on 22/12/2026",
     "KWD", "payment", 12.5, "KWD", "The Sultan Center", "7788", datetime(2026, 12, 22)),
    ("Oman",
     "Your card XX3344 was used for OMR 7.250 at LULU OMAN on 21-12-2026 10:05",
     "OMR", "payment", 7.25, "OMR", "Lulu Oman", "3344", datetime(2026, 12, 21, 10, 5)),
    ("Egypt CIB (Arabic, pounds)",
     "تم خصم مبلغ 250.00 جنيه من بطاقتك المنتهية بـ 1234 لدى CARREFOUR يوم 25/12/2026",
     "EGP", "payment", 250.0, "EGP", "Carrefour", "1234", datetime(2026, 12, 25)),
    ("Saudi money received (Arabic)",
     "حوالة واردة\nمبلغ: 5,000.00 SAR\nمن: شركة الاتصالات\nفي: 25/12/26",
     "SAR", "income", 5000.0, "SAR", "شركة الاتصالات", None, datetime(2026, 12, 25)),

    # ---------- South Asia ----------
    ("India HDFC card",
     "Spent Rs.2,499.00 On HDFC Bank Card 1234 At AMAZON PAY INDIA On 2026-12-25:14:05:22 "
     "Bal Rs.12,345.00 Not You? Call 18002586161",
     "INR", "payment", 2499.0, "INR", "Amazon Pay", "1234", datetime(2026, 12, 25, 14, 5)),
    ("India HDFC UPI",
     "HDFC Bank: Rs.7,361.93 debited from A/c XX1489 on 03-11-25. VPA netmeds@icici. "
     "UPI Ref: 549264265572. Not you? Call 18002586161",
     "INR", "payment", 7361.93, "INR", "Netmeds", "1489", datetime(2025, 11, 3)),
    ("India ICICI UPI",
     "ICICI Bank Acct XX280 debited for Rs 598.10 on 02-Jun-26; Dominos Pizza credited. "
     "UPI:207554339160. Call 18002662 for dispute.",
     "INR", "payment", 598.1, "INR", "Dominos Pizza", "280", datetime(2026, 6, 2)),
    ("India ICICI money received",
     "Dear Customer, Acct XX280 is credited with Rs 21000.00 on 04-May-26 from ASHISH "
     "MAHENDRA. UPI:122599212796-ICICI Bank.",
     "INR", "income", 21000.0, "INR", "Ashish Mahendra", "280", datetime(2026, 5, 4)),
    ("India PNB UPI",
     "A/c X0298 debited INR 80.00 Dt 20-05-26 21:25:48 to VARISH thru UPI:650693182061."
     "Bal INR 165.00 Not u?Fwd this SMS to 9264092640 to block UPI.-PNB",
     "INR", "payment", 80.0, "INR", "Varish", "0298", datetime(2026, 5, 20, 21, 25)),
    ("India SBI UPI without a currency",
     "Dear UPI user A/C X1234 debited by 250.0 on date 25Dec26 trf to SWIGGY Refno "
     "123456789012. If not u? call 1800111109. -SBI",
     "INR", "payment", 250.0, "INR", "Swiggy", "1234", datetime(2026, 12, 25)),
    ("India rupee sign",
     "₹1,23,456.00 spent on Axis Bank Card XX5566 at CROMA on 20-12-2026",
     "INR", "payment", 123456.0, "INR", "Croma", "5566", datetime(2026, 12, 20)),
    ("India salary credit",
     "Rs.50,000.00 credited to a/c **1234 on 30-Nov-26 by NEFT/ACME CORP. Avl bal Rs.62,540",
     "INR", "income", 50000.0, "INR", None, "1234", datetime(2026, 11, 30)),
    ("Pakistan",
     "PKR 2,500.00 debited from your A/C ****1234 at KFC on 25-Dec-26",
     "PKR", "payment", 2500.0, "PKR", "KFC", "1234", datetime(2026, 12, 25)),
    ("Pakistan with 'Rs'",
     "Rs. 1,200 paid at IMTIAZ SUPER MARKET with card ***9012 on 24/12/2026",
     "PKR", "payment", 1200.0, "PKR", "Imtiaz Super Market", "9012", datetime(2026, 12, 24)),
    ("Bangladesh",
     "Tk 1,500.00 has been debited from your card ending 4455 at SHWAPNO on 23-12-2026",
     "BDT", "payment", 1500.0, "BDT", "Shwapno", "4455", datetime(2026, 12, 23)),
    ("Sri Lanka",
     "LKR 3,450.00 spent at KEELLS SUPER using card ending 8877 on 22/12/2026",
     "LKR", "payment", 3450.0, "LKR", "Keells Super", "8877", datetime(2026, 12, 22)),

    # ---------- Africa ----------
    ("Kenya M-Pesa paid to a shop",
     "TIA1234XYZ Confirmed. Ksh1,500.00 paid to NAIVAS SUPERMARKET. on 26/12/26 at 10:15 AM."
     "New M-PESA balance is Ksh3,250.00. Transaction cost, Ksh0.00.",
     "KES", "payment", 1500.0, "KES", "Naivas Supermarket", None, datetime(2026, 12, 26, 10, 15)),
    ("Kenya M-Pesa sent to a person",
     "TIB5678ABC Confirmed. Ksh2,000.00 sent to JOHN DOE 0712345678 on 25/12/26 at 3:29 PM. "
     "New M-PESA balance is Ksh1,250.00. Transaction cost, Ksh33.00.",
     "KES", "payment", 2000.0, "KES", "John Doe", None, datetime(2026, 12, 25, 15, 29)),
    ("Kenya M-Pesa received",
     "UCP75AJSX1 Confirmed. You have received Ksh5,000.00 from MARY WANJIKU 0745***638 on "
     "24/12/26 at 9:02 AM New M-PESA balance is Ksh6,250.00.",
     "KES", "income", 5000.0, "KES", "Mary Wanjiku", None, datetime(2026, 12, 24, 9, 2)),
    ("Nigeria GTBank debit",
     "Acct: 0123***789\nAmt: NGN5,000.00 DR\nDesc: POS PURCHASE AT SHOPRITE LEKKI\n"
     "Avail Bal: NGN45,000.00\nDate: 25-12-2026 14:30",
     "NGN", "payment", 5000.0, "NGN", "Shoprite Lekki", "789", datetime(2026, 12, 25, 14, 30)),
    ("Nigeria GTBank credit",
     "Acct: 0123***789\nAmt: NGN20,000.00 CR\nDesc: TRF FROM JOHN OKAFOR\n"
     "Avail Bal: NGN65,000.00\nDate: 24-12-2026 09:10",
     "NGN", "income", 20000.0, "NGN", "John Okafor", "789", datetime(2026, 12, 24, 9, 10)),
    ("Nigeria naira sign",
     "Debit: ₦3,500.00 at CHICKEN REPUBLIC via card ****2211 on 23-Dec-2026",
     "NGN", "payment", 3500.0, "NGN", "Chicken Republic", "2211", datetime(2026, 12, 23)),
    ("Ghana",
     "GHS 85.00 debited from your account ****3321 at MELCOM on 22/12/2026",
     "GHS", "payment", 85.0, "GHS", "Melcom", "3321", datetime(2026, 12, 22)),
    ("South Africa (code)",
     "ZAR 450.00 paid from cheq a/c ..123456 @ CHECKERS on 21/12/2026",
     "ZAR", "payment", 450.0, "ZAR", "Checkers", None, datetime(2026, 12, 21)),
    ("Morocco (French, dirhams)",
     "Paiement de 230,00 MAD chez MARJANE le 25/12/2026 avec votre carte ****4433",
     "MAD", "payment", 230.0, "MAD", "Marjane", "4433", datetime(2026, 12, 25)),

    # ---------- Europe ----------
    ("UK",
     "Barclays: £12.50 spent at TESCO STORES on your card ending 1234 on 24/12/2026",
     "GBP", "payment", 12.5, "GBP", "Tesco Stores", "1234", datetime(2026, 12, 24)),
    ("France",
     "Paiement de 23,90 EUR chez CARREFOUR le 25/12/2026 avec votre carte ****1234. "
     "Solde: 1 234,56 EUR",
     "EUR", "payment", 23.9, "EUR", "Carrefour", "1234", datetime(2026, 12, 25)),
    ("Germany",
     "Kartenzahlung 23,45 EUR bei REWE am 25.12.2026 mit Karte ****5678",
     "EUR", "payment", 23.45, "EUR", "Rewe", "5678", datetime(2026, 12, 25)),
    ("Spain",
     "Compra de 45,60 € en MERCADONA con tu tarjeta terminada en 1234 el 24/12/2026",
     "EUR", "payment", 45.6, "EUR", "Mercadona", "1234", datetime(2026, 12, 24)),
    ("Turkey",
     "Kartınızla 25.12.2026 14:30'da 245,50 TL harcama yapılmıştır.",
     "TRY", "payment", 245.5, "TRY", None, None, datetime(2026, 12, 25, 14, 30)),

    # ---------- Americas ----------
    ("USA Chase",
     "Chase: You made a $45.67 transaction with STARBUCKS on Dec 25, 2026 at 8:15 AM ET.",
     "USD", "payment", 45.67, "USD", "Starbucks", None, datetime(2026, 12, 25, 8, 15)),
    ("USA charge on a card",
     "A $120.00 charge was made on your card ending in 4321 at AMAZON.COM on 12/24/2026",
     "USD", "payment", 120.0, "USD", "Amazon.com", "4321", datetime(2026, 12, 24)),
    ("Canada",
     "CA$ 64.20 purchase at COSTCO with card ending 1122 on 2026-12-23",
     "CAD", "payment", 64.2, "CAD", "Costco", "1122", datetime(2026, 12, 23)),
    ("Mexico ($ means pesos)",
     "Compra aprobada por $1.234,50 en OXXO el 25/12/2026 con tu tarjeta terminada en 1234",
     "MXN", "payment", 1234.5, "MXN", "Oxxo", "1234", datetime(2026, 12, 25)),
    ("Brazil",
     "Compra aprovada no seu cartão final 1234 no valor de R$ 89,90 em PADARIA PAO QUENTE "
     "em 25/12/2026 às 08:15",
     "BRL", "payment", 89.9, "BRL", "Padaria Pao Quente", "1234", datetime(2026, 12, 25, 8, 15)),

    # ---------- East and South-East Asia ----------
    ("Malaysia",
     "Maybank: RM12.50 spent at GRAB* on 25/12/26 using card ending 3456",
     "MYR", "payment", 12.5, "MYR", "Grab", "3456", datetime(2026, 12, 25)),
    ("Indonesia",
     "Transaksi sebesar Rp 150.000 di INDOMARET pada 25/12/2026 14:30 kartu ****9988",
     "IDR", "payment", 150000.0, "IDR", "Indomaret", "9988", datetime(2026, 12, 25, 14, 30)),
    ("Philippines (month first)",
     "PHP 1,250.00 was charged to your card ending 1234 at SM SUPERMARKET on 12/25/26",
     "PHP", "payment", 1250.0, "PHP", "SM Supermarket", "1234", datetime(2026, 12, 25)),
    ("Singapore",
     "DBS: SGD 18.40 spent at FAIRPRICE on your card ending 5544 on 24 Dec 2026",
     "SGD", "payment", 18.4, "SGD", "Fairprice", "5544", datetime(2026, 12, 24)),
    ("Paid abroad: euros on a Qatar card",
     "Your card ending 7836 used for EUR 30.00 at LOUVRE MUSEUM at 11:05 20-Dec-26",
     "QAR", "payment", 30.0, "EUR", "Louvre Museum", "7836", datetime(2026, 12, 20, 11, 5)),
]


@pytest.mark.parametrize(
    ("where", "text", "home", "kind", "amount", "currency", "merchant", "card", "paid_at"),
    WORLD, ids=[row[0] for row in WORLD])
def test_bank_sms_from_around_the_world(where, text, home, kind, amount, currency, merchant,
                                        card, paid_at):
    sms = parse(text, home=home, today=TODAY)
    assert (sms.kind, sms.amount, sms.currency) == (kind, amount, currency)
    assert sms.merchant == merchant
    assert sms.card_last4 == card
    assert sms.paid_at == paid_at


NOT_SPENDING = [
    ("English one-time password", "Your OTP is 482913 for a payment of QAR 50.00. Do not share."),
    ("Arabic one-time password", "رمز التحقق الخاص بك هو 4829 لعملية شراء بمبلغ 50 ر.س"),
    ("Spanish code", "Tu código de verificación es 123456 para la compra de $500"),
    ("Declined", "Your card ending 1234 was declined for USD 25.00 at NETFLIX"),
    ("Declined, Arabic", "عملية مرفوضة: مبلغ 30 ر.س لدى نون - رصيد غير كاف"),
    ("Declined, Portuguese", "Compra recusada no valor de R$ 50,00 em LOJA X"),
    ("Card bill payment",
     "Thank you for your payment of AED 2,000.00 towards your credit card ending 1234"),
    ("Advert", "Congratulations! Get 20% cashback offer on your next purchase. T&C apply"),
]


@pytest.mark.parametrize(("what", "text"), NOT_SPENDING, ids=[row[0] for row in NOT_SPENDING])
def test_messages_that_are_not_spending_are_ignored(what, text):
    assert parse(text, today=TODAY).kind == "ignored"


@pytest.mark.parametrize(("text", "home", "currency"), [
    ("$12.00 spent at SUBWAY", None, "USD"),              # no hint: US dollars
    ("$12.00 spent at SUBWAY", "AUD", "AUD"),             # an Australian user: Australian dollars
    ("Rs. 500 spent at DARAZ", "PKR", "PKR"),
    ("Rs. 500 spent at FLIPKART", "INR", "INR"),
    ("Rs. 500 spent at FLIPKART", None, "INR"),
    ("kr 250 betalt hos REMA 1000", "NOK", "NOK"),
    ("25 ريال لدى المطعم شراء", "QAR", "QAR"),
])
def test_shared_signs_follow_the_users_currency(text, home, currency):
    assert parse(text, home=home, today=TODAY).currency == currency


def test_a_date_without_a_year_is_the_last_one_that_passed():
    assert parse("INR 99.00 spent at ZOMATO on 25-Dec", today=TODAY).paid_at == \
        datetime(2026, 12, 25)
    assert parse("INR 99.00 spent at ZOMATO on 28-Dec", today=TODAY).paid_at == \
        datetime(2025, 12, 28)      # the 28th has not come yet this year


@pytest.mark.parametrize(("merchant", "category"), [
    ("Swiggy", "Food"), ("Naivas Supermarket", "Food"), ("Oxxo", "Food"), ("Indomaret", "Food"),
    ("Mercadona", "Other"), ("Grab", "Transport"), ("Shell", "Transport"), ("Salik", "Transport"),
    ("Safaricom", "Bills"), ("Jio", "Bills"), ("Flipkart", "Shopping"), ("Jumia", "Shopping"),
    ("Apollo Pharmacy", "Health"), ("Farmacia Guadalajara", "Health"),
])
def test_world_shops_get_a_category(merchant, category):
    assert guess_category(merchant) == category


# ---------- Credited and debited ----------

@pytest.mark.parametrize(("text", "kind", "amount", "merchant"), [
    ("Rs.500.00 debited from A/c XX1234 on 26-Dec-26 at SWIGGY. Avl Bal Rs.9,500",
     "payment", 500.0, "Swiggy"),
    ("Rs.50,000.00 credited to a/c XX1234 on 26-Dec-26 by NEFT from ACME CORP. Avl Bal Rs.59,500",
     "income", 50000.0, "Acme"),
    # Both words: what happened to YOUR account decides
    ("INR 2,000.00 debited from A/c XX1234 and credited to RAVI KUMAR on 26-12-26. UPI Ref 1234",
     "payment", 2000.0, "Ravi Kumar"),
    ("Rs 500 credited to a/c XX1234 by UPI from RAVI on 26-12-26. Not you? Report as debit fraud",
     "income", 500.0, "Ravi"),
    ("Your Debit Card account XX1234 is credited with INR 1,000.00 on 26/12/2026",
     "income", 1000.0, None),                      # "Debit Card" is the card's name, not a debit
    ("Refund of Rs 299.00 from AMAZON credited to your card XX1234 on 26-12-26",
     "refund", 299.0, "Amazon"),
    ("Reversal of INR 150.00 credited to A/c XX1234 for failed txn on 26-12-26",
     "refund", 150.0, None),                       # money back, even though it says "failed"
])
def test_credited_and_debited(text, kind, amount, merchant):
    sms = parse(text, home="INR", today=TODAY)
    assert (sms.kind, sms.amount, sms.merchant) == (kind, amount, merchant)
