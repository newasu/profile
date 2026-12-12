"""Print the CV pages to PDF with Chrome, next to each page (run by .github/workflows/pages.yml on the built site):
    work/Wasu_Kudisthalert_Resume.pdf     work/Wasu_Kudisthalert_CV.pdf     (+ _TH: Thai)
    personal/Wasu_Kudisthalert_Resume_Full.pdf personal/Wasu_Kudisthalert_CV_Full.pdf (+ _TH: Thai)
Masked (the page default). The pages' "Print PDF" button downloads these; with revealed names it prints live.
    python3 export_pdfs.py site
"""
import asyncio, functools, http.server, socketserver, sys, threading
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(sys.argv[1]).resolve()
PORT = 8766
PAGES = {"work": "", "personal": "_Full"}            # page -> file name suffix (the full CV says so in its name)
VIEWS = {"resume": ("Resume", 1), "cv": ("CV", 2)}   # view -> file name, expected page count
LANGS = {"en": "", "th": "_TH"}                      # lang -> file name suffix


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def main():
    httpd, failed = serve(), 0
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1400, "height": 1000})
        for site, full in PAGES.items():
            for (view, (name, pages)), (lang, suffix) in ((v, l) for v in VIEWS.items() for l in LANGS.items()):
                out = ROOT / site / f"Wasu_Kudisthalert_{name}{full}{suffix}.pdf"
                try:
                    await page.goto(f"http://127.0.0.1:{PORT}/{site}/?view={view}&lang={lang}", wait_until="networkidle")
                    await page.evaluate("document.fonts.ready")
                    await page.wait_for_timeout(800)
                    await page.emulate_media(media="print")
                    pdf = await page.pdf(prefer_css_page_size=True, print_background=True)
                    await page.emulate_media(media="screen")
                    n = pdf.count(b"/Type /Page") - pdf.count(b"/Type /Pages")
                    if n != pages:
                        raise RuntimeError(f"{n} pages, expected {pages}")
                    out.write_bytes(pdf)
                    print(f"{out.relative_to(ROOT)}: {n} page(s), {len(pdf) // 1024} KB")
                except Exception as e:   # the button then falls back to the browser's own print
                    failed += 1
                    print(f"FAILED {site}/{view}/{lang}: {e}")
        await browser.close()
    httpd.shutdown()
    print(f"done · {failed} failed")


asyncio.run(main())
