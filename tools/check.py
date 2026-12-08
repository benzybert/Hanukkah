"""Render the site at phone and desktop widths, save screenshots, and print JS errors.

Usage (from the project root):
    pip install playwright && playwright install chromium
    python3 tools/check.py

Screenshots go to ./shots/. External requests (fonts, CDN) are blocked so the
check runs offline; the globe falls back to its text message when d3 is missing.
"""
import asyncio
import functools
import http.server
import pathlib
import threading

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SHOTS = ROOT / "shots"
SECTIONS = ["wabi", "cards", "t101", "process", "stories", "journal", "globe", "blend"]


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def main():
    SHOTS.mkdir(exist_ok=True)
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for w, h, tag in [(390, 844, "phone"), (1280, 900, "desk")]:
            page = await browser.new_page(viewport={"width": w, "height": h})
            errs = []
            page.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))
            page.on("console", lambda m: errs.append(f"CONSOLE {m.type}: {m.text}") if m.type == "error" else None)
            await page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("http://127.0.0.1") else r.abort())
            await page.goto(base)
            await page.wait_for_timeout(1200)
            sw = await page.evaluate("document.documentElement.scrollWidth")
            order = await page.evaluate("[...document.querySelectorAll('header,section,nav,footer')].map(e=>e.id||e.tagName).join(' > ')")
            print(f"[{tag}] scrollWidth={sw} (viewport {w})")
            print(f"[{tag}] order: {order}")
            for sec in SECTIONS:
                el = await page.query_selector("#" + sec)
                if el:
                    await el.screenshot(path=str(SHOTS / f"{tag}_{sec}.png"))
            real = [e for e in errs if "net::" not in e and "Failed to load" not in e]
            print(f"[{tag}] errors: {real or 'none'}")
        await browser.close()
    httpd.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
