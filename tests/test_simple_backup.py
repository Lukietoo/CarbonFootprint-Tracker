"""Restore synthetic Streamlit backups through the same upload and button as a user."""
import json
from pathlib import Path

import pytest

pytest.importorskip("streamlit.testing.v1")
pytest.importorskip("plotly")
from streamlit.testing.v1 import AppTest

pytestmark = pytest.mark.skipif(
    not hasattr(AppTest, "file_uploader"), reason="Requires Streamlit file uploader testing support"
)
APP = Path(__file__).resolve().parents[1] / "simple_app.py"
ORIGINAL = {"description": "Original", "amount": 40, "carbon_kg": 12, "category": "other", "date": None}
PURCHASE = {"description": "Café", "amount": 10, "carbon_kg": 3, "category": "other"}


def backup(rows):
    return json.dumps({"transactions": rows}, ensure_ascii=False).encode("utf-8")


def manager():
    at = AppTest.from_file(str(APP), default_timeout=20)
    at.session_state["transactions"] = [ORIGINAL.copy()]
    at.run()
    at.radio[0].set_value("Data Manager").run()
    assert not at.exception
    return at


def upload(at, payload):
    at.file_uploader(key="json_upload").upload("backup.json", payload, "application/json").run()
    assert not at.exception
    assert not at.error
    assert at.session_state["transactions"] == [ORIGINAL]
    at.button(key="import_data_button").click().run()
    assert not at.exception


@pytest.mark.parametrize("payload", [
    b"\xff", b"{", b"null", b"[]", b"{}", backup(None), backup([]), backup({"a": PURCHASE}),
    backup([PURCHASE, []]), backup([PURCHASE, {}]),
])
def test_bad_backup_keeps_current_session(payload):
    at = manager()
    upload(at, payload)
    assert at.error
    assert at.session_state["transactions"] == [ORIGINAL]


@pytest.mark.parametrize("field,value", [
    ("description", " "), ("category", []), ("date", 0),
    ("amount", True), ("amount", "10"), ("amount", 0), ("amount", -5),
    ("amount", 10 ** 400), ("amount", float("inf")), ("carbon_kg", None),
    ("carbon_kg", -1), ("carbon_kg", False), ("carbon_kg", float("nan")),
])
def test_invalid_second_purchase_rejects_entire_backup(field, value):
    at = manager()
    upload(at, backup([PURCHASE, {**PURCHASE, field: value}]))
    assert "2" in at.error[0].value and field in at.error[0].value
    assert at.session_state["transactions"] == [ORIGINAL]


def test_finite_rows_with_overflowing_total_do_not_replace_session():
    at = manager()
    upload(at, backup([{**PURCHASE, "amount": 1e308}] * 2))
    assert "total too large" in at.error[0].value
    assert at.session_state["transactions"] == [ORIGINAL]


def test_undated_backup_replaces_session_only_after_click_and_round_trips():
    at = manager()
    rows = [PURCHASE, {**PURCHASE, "date": None, "carbon_kg": 0}]
    upload(at, b"\xef\xbb\xbf" + backup(rows))
    assert not at.error
    expected = [{**PURCHASE, "date": None}, rows[1]]
    assert at.session_state["transactions"] == expected
    assert json.loads(at.code[0].value)["transactions"] == expected
    at.radio[0].set_value("Dashboard").run()
    assert not at.exception
    assert any(m.value == "$20.00" for m in at.metric)
    assert any("2 purchase(s)" in warning.value for warning in at.warning)
