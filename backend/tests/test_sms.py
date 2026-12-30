"""Bank SMS endpoints: the phone link, receiving SMS, and the list in the app."""
import pytest

from app.services import rate_service, sms_service

CBQ = ("Debit Card **0286 \nwas used for QAR 20.12\nat Talabat QFC LLC\nat 18:14\n19-Dec-26\n"
       "Balance: QAR 1,109.75\nEnquiry 44490000")
OTP = "Your OTP for the transaction of QAR 250.00 at Amazon is 482913. Do not share it."
ATM = "Cash withdrawal of QAR 500.00 from ATM QNB TOWER using card ending 3344 on 16/12/2026"
REFUND = "A refund of QAR 35.00 from Snoonu has been credited to your card ***9911 on 15-Dec-2026."
ABROAD = "Your credit card xx4455 was debited with 1,000.00 INR at SWIGGY on 2026-12-17."


@pytest.fixture
def key(client) -> str:
    response = client.post("/api/sms/link")
    assert response.status_code == 201
    body = response.json()
    assert body["inbox_url"].endswith("/api/sms/inbox")
    return body["key"]


def send(anon_client, key, text, *, as_json=True):
    if as_json:
        return anon_client.post("/api/sms/inbox", json={"text": text}, headers={"X-SMS-Key": key})
    return anon_client.post("/api/sms/inbox", content=text.encode(),
                            headers={"X-SMS-Key": key, "Content-Type": "text/plain"})


def expenses(client):
    return client.get("/api/expenses").json()


# ---------- The phone link ----------

def test_link_status_before_and_after(client, key):
    status = client.get("/api/sms/link").json()
    assert status["enabled"] is True and status["last_used_at"] is None


def test_without_a_valid_key_nothing_is_received(anon_client, client, key):
    assert anon_client.post("/api/sms/inbox", json={"text": CBQ}).status_code == 401
    assert send(anon_client, "sms_wrong", CBQ).status_code == 401
    assert expenses(client) == []


def test_a_new_key_replaces_the_old_one(anon_client, client, key):
    new_key = client.post("/api/sms/link").json()["key"]
    assert send(anon_client, key, CBQ).status_code == 401
    assert send(anon_client, new_key, CBQ).status_code == 200


def test_unlinking_stops_the_key(anon_client, client, key):
    assert client.delete("/api/sms/link").status_code == 204
    assert client.get("/api/sms/link").json()["enabled"] is False
    assert send(anon_client, key, CBQ).status_code == 401


def test_only_a_hash_of_the_key_is_stored(client, key, db_session):
    from app.models import SmsLink
    link = db_session.query(SmsLink).one()
    assert key not in link.token_hash


def test_the_demo_account_cannot_link_a_phone(login_as):
    demo = login_as("demo@example.com")
    assert demo.post("/api/sms/link").status_code == 403


# ---------- Receiving ----------

def test_a_payment_sms_becomes_an_expense_at_once(anon_client, client, key):
    result = send(anon_client, key, CBQ).json()
    assert result["status"] == "added" and result["duplicate"] is False
    [expense] = expenses(client)
    assert expense["amount"] == 20.12
    assert expense["category"] == "Food"                  # Talabat
    assert expense["description"] == "Talabat"
    assert expense["spent_on"] == "2026-12-19"
    assert expense["source"] == "sms"
    assert client.get("/api/sms/link").json()["last_used_at"] is not None


def test_plain_text_works_too(anon_client, client, key):
    assert send(anon_client, key, CBQ, as_json=False).json()["status"] == "added"
    assert len(expenses(client)) == 1


def test_the_same_sms_twice_is_added_once(anon_client, client, key):
    send(anon_client, key, CBQ)
    again = send(anon_client, key, CBQ).json()
    assert again["duplicate"] is True
    assert len(expenses(client)) == 1


def test_two_payments_at_the_same_shop_minutes_apart_are_both_added(anon_client, client, key):
    # Real case: two ice creams at Baskin Robbins, 20:30 and 20:32 - not the same SMS twice
    for amount, clock, balance in [("13.00", "20:30", "1,025.12"), ("11.00", "20:32", "1,014.12")]:
        text = (f"Debit Card **0286\nwas used for QAR {amount}\nat BASKIN ROBBINS-LULU\n"
                f"at {clock}\n22-Dec-26\nBalance: QAR {balance}\nEnquiry 44490000")
        assert send(anon_client, key, text).json()["duplicate"] is False
    found = sorted((e["amount"], e["description"]) for e in expenses(client))
    assert found == [(11.0, "Baskin Robbins-Lulu"), (13.0, "Baskin Robbins-Lulu")]


def test_otp_is_kept_in_the_list_but_not_added(anon_client, client, key):
    result = send(anon_client, key, OTP).json()
    assert (result["status"], result["reason"]) == ("ignored", "One-time password")
    saved = client.get("/api/sms/messages").json()["messages"][0]["text"]
    assert "482913" not in saved                             # the code is never stored
    assert "QAR 250.00 at Amazon" in saved
    assert expenses(client) == []


def test_withdrawal_waits_for_a_check(anon_client, client, key):
    result = send(anon_client, key, ATM).json()
    assert result["status"] == "check"
    assert expenses(client) == []


def test_refund_becomes_income(anon_client, client, key):
    assert send(anon_client, key, REFUND).json()["status"] == "added"
    [income] = client.get("/api/income").json()
    assert income["amount"] == 35.0 and income["description"] == "Refund: Snoonu"


def test_paid_abroad_is_converted(anon_client, client, key, monkeypatch):
    monkeypatch.setattr(rate_service, "_download",
                        lambda url: {"date": "2026-12-17", "inr": {"qar": 0.0437}})
    assert send(anon_client, key, ABROAD).json()["status"] == "added"
    [expense] = expenses(client)
    assert (expense["amount"], expense["original_currency"], expense["original_amount"]) == \
        (43.7, "INR", 1000.0)


def test_without_an_exchange_rate_it_waits_for_a_check(anon_client, client, key, monkeypatch):
    def offline(url):
        raise OSError("no network")
    monkeypatch.setattr(rate_service, "_download", offline)
    result = send(anon_client, key, ABROAD).json()
    assert result["status"] == "check" and "exchange rate" in result["reason"]


def test_bad_bodies_are_refused(anon_client, key):
    assert anon_client.post("/api/sms/inbox", content=b"{oops", headers={
        "X-SMS-Key": key, "Content-Type": "application/json"}).status_code == 422
    assert send(anon_client, key, "x" * 5000, as_json=False).status_code == 413


def test_a_flood_is_stopped(anon_client, client, key, monkeypatch):
    monkeypatch.setattr(sms_service, "MAX_PER_DAY", 2)
    for n in range(2):
        assert send(anon_client, key, f"Info {n}").status_code == 200
    assert send(anon_client, key, "Info 3").status_code == 429


def test_paste_works_without_a_phone_even_on_demo(login_as):
    demo = login_as("demo@example.com")
    result = demo.post("/api/sms/paste", json={"text": CBQ}).json()
    assert result["status"] == "added"


# ---------- The list in the app ----------

def test_list_shows_what_was_read_with_the_balance_hidden(anon_client, client, key):
    send(anon_client, key, CBQ)
    send(anon_client, key, OTP)
    body = client.get("/api/sms/messages").json()
    assert body["counts"] == {"added": 1, "ignored": 1}
    added = client.get("/api/sms/messages?status=added").json()["messages"]
    assert len(added) == 1
    message = added[0]
    assert (message["merchant"], message["card_last4"], message["category"]) == \
        ("Talabat", "0286", "Food")
    assert message["paid_at"].startswith("2026-12-19T18:14")
    assert "1,109.75" not in message["text"]


def test_remove_deletes_the_expense(anon_client, client, key):
    message_id = send(anon_client, key, CBQ).json()["id"]
    removed = client.post(f"/api/sms/messages/{message_id}/remove").json()
    assert removed["status"] == "removed" and removed["expense_id"] is None
    assert expenses(client) == []
    assert send(anon_client, key, CBQ).json()["duplicate"] is True   # not added back


def test_remove_a_refund_deletes_the_income(anon_client, client, key):
    message_id = send(anon_client, key, REFUND).json()["id"]
    client.post(f"/api/sms/messages/{message_id}/remove")
    assert client.get("/api/income").json() == []


def test_add_a_waiting_one_with_another_category(anon_client, client, key):
    message_id = send(anon_client, key, ATM).json()["id"]
    added = client.post(f"/api/sms/messages/{message_id}/add",
                        json={"category": "Other", "description": "Cash for the week"}).json()
    assert added["status"] == "added"
    [expense] = expenses(client)
    assert (expense["amount"], expense["description"], expense["source"]) == \
        (500.0, "Cash for the week", "sms")


def test_add_refuses_an_unknown_category(anon_client, client, key):
    message_id = send(anon_client, key, ATM).json()["id"]
    assert client.post(f"/api/sms/messages/{message_id}/add",
                       json={"category": "Nope"}).status_code == 422


def test_an_ignored_sms_without_amount_cannot_be_added(anon_client, client, key):
    message_id = send(anon_client, key, "Our branches close at 1 pm today").json()["id"]
    assert client.post(f"/api/sms/messages/{message_id}/add", json={}).status_code == 422


def test_other_users_cannot_see_or_change_my_sms(anon_client, client, key, login_as):
    message_id = send(anon_client, key, CBQ).json()["id"]
    other = login_as("someone@example.com")
    assert other.get("/api/sms/messages").json()["messages"] == []
    assert other.post(f"/api/sms/messages/{message_id}/remove").status_code == 404


# ---------- Learning the category of a shop ----------

def test_changing_the_category_is_remembered_for_that_shop(anon_client, client, key):
    send(anon_client, key, CBQ)
    [expense] = expenses(client)
    client.put(f"/api/expenses/{expense['id']}", json={**expense, "category": "Other", "tags": []})
    send(anon_client, key, CBQ.replace("20.12", "33.00"))          # the next Talabat order
    categories = sorted(e["category"] for e in expenses(client))
    assert categories == ["Other", "Other"]


def test_a_learned_category_follows_a_rename(anon_client, client, key):
    created = client.post("/api/categories/mine",
                          json={"name": "Takeaway", "color": "#e67e22", "icon": "🥡"})
    assert created.status_code == 201
    send(anon_client, key, CBQ)
    [expense] = expenses(client)
    client.put(f"/api/expenses/{expense['id']}",
               json={**expense, "category": "Takeaway", "tags": []})
    category = created.json()
    client.put(f"/api/categories/mine/{category['id']}",
               json={"name": "Delivery", "color": "#e67e22", "icon": "🥡", "hidden": False})
    send(anon_client, key, CBQ.replace("20.12", "33.00"))
    assert sorted(e["category"] for e in expenses(client)) == ["Delivery", "Delivery"]


def test_deleting_the_account_deletes_the_sms_data(anon_client, client, key, db_session):
    from app.models import MerchantRule, SmsLink, SmsMessage
    send(anon_client, key, CBQ)
    response = client.request("DELETE", "/api/auth/me", json={"password": "secret-pass-123"})
    assert response.status_code == 204
    assert db_session.query(SmsMessage).count() == 0
    assert db_session.query(SmsLink).count() == 0
    assert db_session.query(MerchantRule).count() == 0


def test_update_the_reason_and_category_from_the_list(anon_client, client, key):
    message_id = send(anon_client, key, CBQ).json()["id"]
    updated = client.put(f"/api/sms/messages/{message_id}/expense",
                         json={"description": "Dinner for the team", "category": "Other"}).json()
    assert (updated["description"], updated["category"]) == ("Dinner for the team", "Other")
    [expense] = expenses(client)
    assert expense["description"] == "Dinner for the team"
    send(anon_client, key, CBQ.replace("20.12", "41.00"))          # Talabat is now "Other"
    assert sorted(e["category"] for e in expenses(client)) == ["Other", "Other"]


def test_update_needs_an_expense(anon_client, client, key):
    message_id = send(anon_client, key, OTP).json()["id"]
    response = client.put(f"/api/sms/messages/{message_id}/expense", json={"description": "x"})
    assert response.status_code == 409


# ---------- Anywhere in the world ----------

def test_a_user_in_kenya_gets_m_pesa_payments_and_money_received(anon_client, client, key):
    assert client.patch("/api/auth/me", json={"currency": "KES"}).status_code == 200
    paid = ("TIA1234XYZ Confirmed. Ksh1,500.00 paid to NAIVAS SUPERMARKET. on 26/12/26 at "
            "10:15 AM.New M-PESA balance is Ksh3,250.00. Transaction cost, Ksh0.00.")
    got = ("UCP75AJSX1 Confirmed. You have received Ksh5,000.00 from MARY WANJIKU 0745***638 on "
           "24/12/26 at 9:02 AM New M-PESA balance is Ksh6,250.00.")
    assert send(anon_client, key, paid).json()["status"] == "added"
    assert send(anon_client, key, got).json()["status"] == "added"

    [expense] = expenses(client)
    assert (expense["amount"], expense["description"], expense["category"]) == \
        (1500.0, "Naivas Supermarket", "Food")
    [income] = client.get("/api/income").json()
    assert (income["amount"], income["description"]) == (5000.0, "From Mary Wanjiku")


def test_the_users_currency_settles_the_dollar_sign(anon_client, client, key):
    client.patch("/api/auth/me", json={"currency": "MXN"})
    text = "Compra aprobada por $1.234,50 en OXXO el 25/12/2026 con tu tarjeta terminada en 1234"
    send(anon_client, key, text)
    [expense] = expenses(client)
    # Pesos, not dollars: added as it is, no conversion needed
    assert (expense["amount"], expense["description"]) == (1234.5, "Oxxo")


def test_big_amounts_in_rupiah_fit(anon_client, client, key):
    client.patch("/api/auth/me", json={"currency": "IDR"})
    send(anon_client, key, "Transaksi sebesar Rp 15.250.000 di ERAFONE pada 25/12/2026 14:30")
    [expense] = expenses(client)
    assert expense["amount"] == 15_250_000.0


def test_money_received_in_another_currency_waits_for_a_check(anon_client, client, key):
    result = send(anon_client, key, "You have received USD 200.00 from JOHN SMITH on 24/12/2026")
    assert result.json()["status"] == "check"
    assert client.get("/api/income").json() == []


def test_every_world_currency_can_be_chosen(client):
    names = client.get("/api/auth/currencies").json()
    assert names[:3] == ["QAR", "AED", "SAR"] and {"KES", "NGN", "IDR", "BRL", "JPY"} <= set(names)
    assert client.patch("/api/auth/me", json={"currency": "ngn"}).json()["currency"] == "NGN"
    assert client.patch("/api/auth/me", json={"currency": "XYZ"}).status_code == 422
