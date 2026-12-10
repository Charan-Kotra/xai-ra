"""Render report/research-report.html to report/XAI-RA-research-report.pdf (needs: pip install playwright)."""

from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
STYLE = "width:100%;text-align:center;font-size:8pt;font-family:serif;"
FOOTER = f'<div style="{STYLE}"><span class="pageNumber"></span></div>'

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto((HERE / "research-report.html").as_uri())
    page.wait_for_load_state("networkidle")
    page.pdf(
        path=str(HERE / "XAI-RA-research-report.pdf"),
        format="Letter",
        prefer_css_page_size=True,
        display_header_footer=True,
        header_template="<div></div>",
        footer_template=FOOTER,
    )
    browser.close()
print("built report/XAI-RA-research-report.pdf")
