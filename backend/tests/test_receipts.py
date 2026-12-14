"""Tests for receipt photos / PDFs on expenses."""
import io

import pytest
from PIL import Image

from app.services import receipt_service


def photo(fmt="JPEG", size=(800, 600), color="white", exif=None) -> bytes:
    out = io.BytesIO()
    image = Image.new("RGB", size, color)
    if exif is not None:
        image.save(out, format=fmt, exif=exif)
    else:
        image.save(out, format=fmt)
    return out.getvalue()


def gps_exif(orientation=None) -> Image.Exif:
    """EXIF like a phone writes: where the photo was taken, the phone, its orientation."""
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"                    # Make
    exif[0x0110] = "SecretPhone 15"               # Model
    if orientation:
        exif[0x0112] = orientation                 # Orientation
    exif[0x8825] = {1: "N", 2: (25.0, 17.0, 10.0), 3: "E", 4: (51.0, 31.0, 50.0)}   # GPS: Doha
    return exif


def expense(client, description="Lulu"):
    response = client.post("/api/expenses", json={
        "amount": 85, "category": "Food", "description": description, "spent_on": "2026-12-05"})
    return response.json()


def upload(client, expense_id, data, name="receipt.jpg", content_type="image/jpeg"):
    return client.put(f"/api/expenses/{expense_id}/receipt",
                      files={"file": (name, data, content_type)})


def stored_image(client, expense_id) -> Image.Image:
    response = client.get(f"/api/expenses/{expense_id}/receipt")
    assert response.status_code == 200
    return Image.open(io.BytesIO(response.content))


# ---------- Uploading photos ----------
def test_upload_and_view_a_photo(client):
    item = expense(client)
    assert item["has_receipt"] is False
    response = upload(client, item["id"], photo())
    assert response.status_code == 200, response.text
    info = response.json()
    assert (info["content_type"], info["original_name"]) == ("image/jpeg", "receipt.jpg")
    assert client.get(f"/api/expenses/{item['id']}").json()["has_receipt"] is True
    assert client.get("/api/expenses").json()[0]["has_receipt"] is True

    file = client.get(f"/api/expenses/{item['id']}/receipt")
    assert file.headers["content-type"] == "image/jpeg"
    assert file.headers["cache-control"] == "private, no-store"
    assert file.headers["x-content-type-options"] == "nosniff"
    assert len(file.content) == info["size"]


def test_location_and_phone_details_are_removed(client):
    item = expense(client)
    original = photo(exif=gps_exif())
    assert b"SecretPhone" in original
    upload(client, item["id"], original)
    stored = client.get(f"/api/expenses/{item['id']}/receipt").content
    assert b"SecretPhone" not in stored
    assert not Image.open(io.BytesIO(stored)).getexif()        # no EXIF at all


def test_phone_photos_are_turned_the_right_way_up(client):
    item = expense(client)
    upload(client, item["id"], photo(size=(800, 600), exif=gps_exif(orientation=6)))
    assert stored_image(client, item["id"]).size == (600, 800)   # rotated 90°


def test_big_photos_are_shrunk(client):
    item = expense(client)
    upload(client, item["id"], photo("PNG", size=(4000, 3000)))
    image = stored_image(client, item["id"])
    assert image.format == "JPEG" and image.size == (1600, 1200)


@pytest.mark.parametrize("fmt", ["PNG", "WEBP"])
def test_png_and_webp_become_jpeg(client, fmt):
    item = expense(client)
    response = upload(client, item["id"], photo(fmt), name=f"r.{fmt.lower()}")
    assert response.json()["content_type"] == "image/jpeg"


def test_a_new_upload_replaces_the_old_one(client):
    item = expense(client)
    upload(client, item["id"], photo(color="white"))
    upload(client, item["id"], photo(color="black"))
    assert stored_image(client, item["id"]).getpixel((10, 10)) == (0, 0, 0)
    assert client.get("/api/receipts/usage").json()["used"] < 50_000


# ---------- PDFs ----------
def test_pdf_is_kept_as_it_is(client):
    item = expense(client)
    pdf = b"%PDF-1.4\n% a tiny test file\n%%EOF\n"
    response = upload(client, item["id"], pdf, name="talabat.pdf", content_type="application/pdf")
    assert response.json()["content_type"] == "application/pdf"
    file = client.get(f"/api/expenses/{item['id']}/receipt")
    assert file.content == pdf and file.headers["content-type"] == "application/pdf"
    assert 'filename="receipt-' in file.headers["content-disposition"]


def test_pdf_over_2_mb_is_refused(client):
    item = expense(client)
    big = b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024)
    assert upload(client, item["id"], big, name="x.pdf").status_code == 400


# ---------- Refused files ----------
@pytest.mark.parametrize("data", [
    b"",
    b"<html><script>alert(1)</script></html>",          # a web page pretending to be a .jpg
    b"\xff\xd8\xff\xe0 not really a jpeg",
])
def test_files_that_are_not_photos_are_refused(client, data):
    item = expense(client)
    response = upload(client, item["id"], data)
    assert response.status_code == 400
    assert client.get(f"/api/expenses/{item['id']}").json()["has_receipt"] is False


def test_gif_is_refused(client):
    item = expense(client)
    assert upload(client, item["id"], photo("GIF"), name="x.gif").status_code == 400


def test_more_than_5_mb_is_refused(client):
    item = expense(client)
    response = upload(client, item["id"], b"\xff" * (5 * 1024 * 1024 + 10))
    assert response.status_code == 413


def test_decompression_bomb_is_refused(client, monkeypatch):
    monkeypatch.setattr(receipt_service, "MAX_PIXELS", 1000)
    item = expense(client)
    assert upload(client, item["id"], photo(size=(100, 100))).status_code == 400


def test_storage_limit_per_user(client, monkeypatch):
    first, second = expense(client, "one"), expense(client, "two")
    upload(client, first["id"], photo())
    used = client.get("/api/receipts/usage").json()["used"]
    monkeypatch.setattr(receipt_service, "MAX_PER_USER", used + 100)
    response = upload(client, second["id"], photo(color="red"))
    assert response.status_code == 413 and "25 MB" in response.json()["detail"]
    # Replacing your own receipt does not count it twice
    assert upload(client, first["id"], photo()).status_code == 200


# ---------- Privacy and clean-up ----------
def test_receipts_are_private(client, login_as):
    item = expense(client)
    upload(client, item["id"], photo())
    other = login_as("someone@example.com")
    url = f"/api/expenses/{item['id']}/receipt"
    assert other.get(url).status_code == 404
    assert upload(other, item["id"], photo()).status_code == 404
    assert other.delete(url).status_code == 404
    assert client.get(url).status_code == 200


def test_needs_login(client, anon_client):
    item = expense(client)
    upload(client, item["id"], photo())
    assert anon_client.get(f"/api/expenses/{item['id']}/receipt").status_code == 401


def test_remove_a_receipt(client):
    item = expense(client)
    upload(client, item["id"], photo())
    assert client.delete(f"/api/expenses/{item['id']}/receipt").status_code == 204
    assert client.get(f"/api/expenses/{item['id']}").json()["has_receipt"] is False
    assert client.get(f"/api/expenses/{item['id']}/receipt").status_code == 404
    assert client.delete(f"/api/expenses/{item['id']}/receipt").status_code == 404


def test_deleting_the_expense_deletes_the_receipt(client, db_session):
    from sqlalchemy import func, select

    from app.models import Receipt
    item = expense(client)
    upload(client, item["id"], photo())
    client.delete(f"/api/expenses/{item['id']}")
    assert db_session.scalar(select(func.count()).select_from(Receipt)) == 0


def test_saving_a_split_receipt_again_keeps_the_photo(client):
    receipt = client.post("/api/expenses/splits", json={
        "description": "Lulu", "spent_on": "2026-12-05",
        "parts": [{"category": "Food", "amount": 300}, {"category": "Health", "amount": 50}],
    }).json()
    upload(client, receipt["parts"][1]["id"], photo(color="black"))
    new = {"description": "Lulu", "spent_on": "2026-12-05",
           "parts": [{"category": "Food", "amount": 280}, {"category": "Health", "amount": 70}]}
    updated = client.put(f"/api/expenses/splits/{receipt['split_id']}", json=new).json()
    assert [p["has_receipt"] for p in updated["parts"]] == [True, False]
    assert stored_image(client, updated["parts"][0]["id"]).getpixel((5, 5)) == (0, 0, 0)


def test_deleting_the_account_deletes_receipts(client, db_session):
    from sqlalchemy import func, select

    from app.models import Receipt
    upload(client, expense(client)["id"], photo())
    response = client.request("DELETE", "/api/auth/me", json={"password": "secret-pass-123"})
    assert response.status_code == 204
    assert db_session.scalar(select(func.count()).select_from(Receipt)) == 0
