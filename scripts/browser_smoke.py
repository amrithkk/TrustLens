"""Optional CI-only browser acceptance of the fictional Rahul workflow."""
import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect


def main():
    with TemporaryDirectory() as directory:
        env = {**os.environ, "TRUSTLENS_DB": str(Path(directory) / "browser.db"),
               "TRUSTLENS_TOKEN_ANALYST": "ci-only-analyst",
               "TRUSTLENS_TOKEN_RAHUL": "ci-only-customer",
               "TRUSTLENS_TOKEN_AUDITOR": "ci-only-auditor"}
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app",
                                   "--host", "127.0.0.1", "--port", "8765"], env=env)
        try:
            for _ in range(80):
                try:
                    with urlopen("http://127.0.0.1:8765/", timeout=1):
                        break
                except OSError:
                    time.sleep(.25)
            else:
                raise RuntimeError("Local demo server failed to start")
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page()
                page.goto("http://127.0.0.1:8765/")

                def connect(token, role):
                    page.locator("#token").fill(token)
                    page.locator("#login").click()
                    expect(page.locator("#role")).to_contain_text(role)
                    expect(page.locator("#status")).to_have_text("Completed.")

                connect("ci-only-analyst", "analyst")
                page.locator("#assess").click()
                expect(page.locator("#decision")).to_contain_text("CLARIFY")
                page.locator("#graph").click()
                expect(page.locator("#graph-result svg")).to_have_count(1)
                connect("ci-only-customer", "customer")
                expect(page.locator("#staff-evidence")).to_be_hidden()
                page.locator("#load").click()
                expect(page.locator("#question")).to_contain_text("official")
                page.locator("#answers").get_by_role("button", name="YES", exact=True).click()
                expect(page.locator("#question")).to_have_text("No question available.")
                connect("ci-only-analyst", "analyst")
                page.locator("#load").click()
                expect(page.locator("#decision")).to_contain_text("ESCALATE")
                page.locator("#action").select_option("CANCEL_SIMULATED")
                page.locator("#reason").fill("Fictional voluntary cancellation")
                page.locator("#review").click()
                expect(page.locator("#facts")).to_contain_text("CANCEL_SIMULATED")
                page.locator("#outcome-status").select_option("SIMULATED_SCAM")
                page.locator("#outcome").click()
                expect(page.locator("#facts")).to_contain_text("CLOSED")
                connect("ci-only-auditor", "auditor")
                page.locator("#load").click()
                page.locator("#timeline").click()
                expect(page.locator("#timeline-result tbody tr")).to_have_count(4)
                browser.close()
            print("Browser Rahul end-to-end scenario passed.")
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
