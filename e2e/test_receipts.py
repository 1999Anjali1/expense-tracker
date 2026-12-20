"""Attach a receipt photo to an expense, view it, then remove it."""
import struct
import zlib

from conftest import confirm
from playwright.sync_api import Page, expect


def tiny_png(width: int = 40, height: int = 60) -> bytes:
    """A small grey PNG made by hand (no image library needed)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\x00" + b"\x80\x80\x80" * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows))
            + chunk(b"IEND", b""))


def test_attach_view_and_remove_a_receipt(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    page.get_by_role("button", name="Add expense", exact=True).click()
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill("85")
    form.get_by_label("Description", exact=True).fill("Lulu groceries")
    form.get_by_role("button", name="Add").click()
    expect(form).to_be_hidden()

    page.get_by_role("button", name="Attach receipt to Lulu groceries").click()
    viewer = page.get_by_role("region", name="Receipt")
    expect(viewer).to_contain_text("No receipt yet")
    viewer.get_by_label("Receipt file").set_input_files(
        files=[{"name": "lulu.png", "mimeType": "image/png", "buffer": tiny_png()}])

    image = viewer.get_by_role("img", name="Receipt for Lulu groceries")
    expect(image).to_be_visible()
    # The server turned the PNG into a JPEG of the same size
    expect(image).to_have_js_property("naturalWidth", 40)
    expect(page.get_by_role("button", name="View receipt of Lulu groceries")).to_be_visible()

    # A file that is not a photo is refused with a clear message
    viewer.get_by_label("Receipt file").set_input_files(
        files=[{"name": "fake.jpg", "mimeType": "image/jpeg", "buffer": b"not a photo"}])
    expect(viewer.get_by_role("alert")).to_contain_text("not a photo or PDF")

    viewer.get_by_role("button", name="Remove").click()
    confirm(page, "Remove")
    expect(viewer).to_contain_text("No receipt yet")
    expect(page.get_by_role("button", name="Attach receipt to Lulu groceries")).to_be_visible()
