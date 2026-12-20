"""Reading bank SMS: the real CBQ format, other banks' usual wording, and what must be ignored."""
from datetime import datetime

import pytest

from app.services.sms_parser import clean_merchant, guess_category, mask, merchant_key, parse

# A real CBQ debit card SMS (card number and balance as the bank sends them)
CBQ = """Debit Card **0286
was used for QAR 20.12
at Talabat QFC LLC
at 18:14
19-Dec-26
Balance: QAR 1,109.75
Enquiry 44490000"""


def test_cbq_debit_card_payment():
    sms = parse(CBQ)
    assert sms.kind == "payment"
    assert (sms.amount, sms.currency) == (20.12, "QAR")
    assert sms.merchant == "Talabat"
    assert sms.card_last4 == "0286"
    assert sms.paid_at == datetime(2026, 12, 19, 18, 14)


def test_the_balance_is_never_taken_as_the_amount():
    sms = parse("Balance: QAR 9,999.00. Your card ***1111 was debited QAR 15.00 at Karwa "
                "on 01/12/2026")
    assert sms.amount == 15.0


@pytest.mark.parametrize(("text", "amount", "currency", "merchant", "card", "paid_at"), [
    ("Purchase of QAR 145.50 at CARREFOUR CITY CENTER on 18/12/2026 14:22 using card ending 7788. "
     "Avl Bal QAR 3,200.00",
     145.5, "QAR", "Carrefour City Center", "7788", datetime(2026, 12, 18, 14, 22)),
    ("Your credit card xx4455 was debited with 1,250.00 INR at SWIGGY on 2026-12-17.",
     1250.0, "INR", "Swiggy", "4455", datetime(2026, 12, 17)),
    ("You spent USD 12.99 at NETFLIX.COM with card ****2020 on 5 Dec 2026",
     12.99, "USD", "Netflix.com", "2020", datetime(2026, 12, 5)),
    ("POS transaction of 75.00 QAR at LULU HYPERMARKET W.L.L on 03-12-2026 using card no. XX9876",
     75.0, "QAR", "Lulu Hypermarket", "9876", datetime(2026, 12, 3)),
])
def test_other_banks_usual_wording(text, amount, currency, merchant, card, paid_at):
    sms = parse(text)
    assert sms.kind == "payment"
    assert (sms.amount, sms.currency, sms.merchant, sms.card_last4, sms.paid_at) == \
        (amount, currency, merchant, card, paid_at)


@pytest.mark.parametrize(("text", "reason"), [
    ("Your OTP for the transaction of QAR 250.00 at Amazon is 482913. Do not share it.",
     "One-time password"),
    ("482913 is your verification code for CBQ Mobile.", "One-time password"),
    ("Your card ending 1234 transaction of QAR 99.00 at Noon was declined due to "
     "insufficient funds.",
     "Declined or failed payment"),
    ("Congratulations! Get 20% cashback on Talabat orders this weekend. T&C apply.",
     "Advertisement"),
    ("Dear customer, our branches will be closed on National Day.", "No amount in the message"),
    ("", "Empty message"),
])
def test_not_spending_is_ignored(text, reason):
    sms = parse(text)
    assert (sms.kind, sms.reason) == ("ignored", reason)


def test_refund_and_withdrawal_are_recognised():
    refund = parse("A refund of QAR 35.00 from Snoonu has been credited to your card ***9911 "
                   "on 15-Dec-2026.")
    assert (refund.kind, refund.amount, refund.merchant) == ("refund", 35.0, "Snoonu")
    atm = parse("Cash withdrawal of QAR 500.00 from ATM QNB TOWER using card ending 3344 "
                "on 16/12/2026")
    assert (atm.kind, atm.amount, atm.merchant) == ("withdrawal", 500.0, "ATM QNB Tower")


def test_an_amount_without_a_clear_meaning_is_unclear():
    sms = parse("QAR 60.00 Karwa 12/12/2026")
    assert sms.kind == "unclear"
    assert sms.amount == 60.0


def test_a_date_that_does_not_exist_is_left_out():
    sms = parse("Purchase of QAR 10.00 at Cafe on 31/02/2026")
    assert sms.kind == "payment"
    assert sms.paid_at is None


def test_shop_names_are_cleaned():
    assert clean_merchant("Talabat QFC LLC") == "Talabat"
    assert clean_merchant("CARREFOUR CITY CENTER") == "Carrefour City Center"
    assert clean_merchant("KFC DOHA") == "KFC"
    assert clean_merchant("Ooredoo Q.P.S.C.") == "Ooredoo"
    assert clean_merchant("LLC") == "LLC"                    # never empty
    assert merchant_key("  TALABAT  ") == merchant_key("talabat")


def test_the_stored_text_hides_the_balance_and_long_numbers():
    text = mask(CBQ + "\nAccount 1234567890123")
    assert "1,109.75" not in text
    assert "1234567890123" not in text and "•••0123" in text
    assert "**0286" in text                                    # already masked by the bank


@pytest.mark.parametrize(("merchant", "category"), [
    ("Talabat", "Food"), ("Karwa Taxi", "Transport"), ("Ooredoo", "Bills"),
    ("Amazon", "Shopping"), ("Aster Pharmacy", "Health"), ("Mystery Shop Xyz", "Shopping"),
    ("Some Place", "Other"), (None, "Other"),
])
def test_category_is_guessed_from_the_shop(merchant, category):
    assert guess_category(merchant) == category
