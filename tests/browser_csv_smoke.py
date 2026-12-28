"""Optional real Chromium regression, against a running standalone app.

Install Playwright separately; run with CARBON_TEST_URL (default localhost:8501)
and optional CHROMIUM_EXECUTABLE. Only fictional purchases are uploaded.
"""
import os
from playwright.sync_api import sync_playwright


def main():
    url = os.environ.get("CARBON_TEST_URL", "http://127.0.0.1:8501/")
    executable = os.environ.get("CHROMIUM_EXECUTABLE")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            **({"executable_path": executable} if executable else {}),
            args=["--no-sandbox"],
        )
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            # Verify the original monthly comparison using the actual app.
            page.get_by_role("button", name="🎲 Load Selected Dataset").click(timeout=45000)
            page.get_by_text("Recorded month estimate", exact=True).wait_for(timeout=45000)
            assert "19.4 kg CO₂" in page.locator("body").inner_text()
            page.close()

            # Fresh session: a refund and invalid row must never affect a valid purchase.
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.get_by_text("Upload CSV", exact=True).click(timeout=45000)
            page.locator("input[type=file]").set_input_files({
                "name": "synthetic.csv",
                "mimeType": "text/csv",
                "buffer": b"date,description,amount\n2025-01-01,Valid purchase,100\n"
                          b"2025-01-02,Refund,-40\n2025-01-03,Malformed,oops\n",
            })
            page.get_by_role("button", name="Process & Add Transactions").click(timeout=45000)
            page.get_by_text("Skipped 2 invalid or non-positive purchase row(s).", exact=True).wait_for(timeout=45000)
            page.get_by_text("Added 1 transactions!", exact=False).wait_for(timeout=15000)
            page.get_by_text("Dashboard", exact=True).first.click(timeout=45000)
            page.get_by_text("Recorded month estimate", exact=True).wait_for(timeout=45000)
            assert "30.0 kg CO₂" in page.locator("body").inner_text()
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
