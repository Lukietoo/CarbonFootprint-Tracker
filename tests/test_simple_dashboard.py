"""Exercise the offline Streamlit app with synthetic purchase records."""
import json
from pathlib import Path

import pytest

pytest.importorskip("streamlit.testing.v1")
pytest.importorskip("plotly")
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "simple_app.py"


def app(transactions):
    at = AppTest.from_file(str(APP), default_timeout=15)
    at.session_state["transactions"] = transactions
    return at.run()


def synthetic(date, amount):
    return {"date": date, "description": "Synthetic purchase", "amount": amount,
            "category": "other", "carbon_kg": amount * 0.3}


def comparison_amount(at):
    chart = json.loads(at.get("plotly_chart")[0].proto.spec)
    return chart["data"][0]["x"][0]


def test_comparison_uses_one_recorded_month_not_all_time():
    at = app([synthetic("2025-01-05", 100), synthetic("2025-02-01", 200),
              synthetic("2025-02-28", 10)])
    assert not at.exception
    # January has 30 kg; the latest recorded month has 63 kg,
    # while the all-time total is 93 kg.
    assert comparison_amount(at) == 63
    month = next(s for s in at.selectbox if s.label == "Recorded month")
    month.select("2025-01").run()
    assert comparison_amount(at) == 30
    assert any(m.label == "Total Emissions" and m.value.startswith("93.0") for m in at.metric)


def test_invalid_date_does_not_become_a_monthly_purchase():
    at = app([synthetic("not-a-date", 100), synthetic("2025-03-12", 50)])
    assert not at.exception
    assert comparison_amount(at) == 15
    assert any("excluded" in warning.value.lower() for warning in at.warning)


def test_suggestions_page_with_no_purchases_does_not_crash():
    """A brand-new session has no purchases; Suggestions used to raise KeyError: 'icon'."""
    at = app([])
    at.radio[0].set_value("Suggestions").run()
    assert not at.exception
    assert any("Start Tracking" in m.value for m in at.markdown)
