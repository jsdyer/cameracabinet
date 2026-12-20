"""Exercise the shipped Camera Cabinet under its public subpath."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import tempfile
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def test_camera(page, url, width):
    page.set_viewport_size({"width": width, "height": 844})
    page.goto(url)
    page.wait_for_selector("#model")
    field = lambda selector: page.locator("#" + selector)
    assert field("model").input_value() == "sun-660"
    assert field("film").inner_text() == "Polaroid 600"
    assert "film pack" in field("power").inner_text()
    assert field("keeper").inner_text() == "$3.43"
    assert field("search").bounding_box()["y"] < 844
    assert field("proof").locator("a").first.get_attribute("href").startswith("https://support.polaroid.com/")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if width in [1280,390]:
        page.screenshot(path=str(ROOT / "browser-checks" / f"sun-{width}.png"), full_page=True)
    field("model").select_option("mini-12")
    assert "LR6" in field("power").inner_text()
    assert field("film").inner_text() == "instax mini"
    field("price").fill("25")
    field("miss").fill("2")
    assert field("keeper").inner_text() == "$3.13"
    assert "8 of 10" in field("math").inner_text()
    assert field("prints").locator(".missed").count() == 2
    assert field("keeper-chart").is_visible() and field("amount-a").inner_text() == "$3.13"
    field("compatible").click()
    assert field("format").input_value() == "mini"
    field("later").click()
    assert field("model").input_value() != "mini-12"
    assert field("film").inner_text() == "instax mini"
    assert field("price").input_value() == "25" and field("miss").input_value() == "2"
    field("earlier").click()
    assert field("model").input_value() == "mini-12"
    field("reset").click()
    field("miss").fill("10")
    assert "No prints" in field("unit").inner_text()
    assert field("keeper-chart").is_hidden()
    assert field("prints").locator(".missed").count() == 10
    field("miss").fill("11")
    assert "Check" in field("unit").inner_text()
    field("restore").click()
    assert field("keeper").inner_text() == "$1.33"
    field("search").fill("sx70")
    assert field("model").input_value() == "sx-70"
    field("search").fill("<img src=x onerror=alert()>")
    assert field("empty").is_visible() and field("cost").is_hidden()
    assert page.locator("#lookup img").count() == 0
    field("reset").click()
    field("format").select_option("sx70")
    assert field("model").locator('option[value="sun-660"]').count() == 0
    field("model").select_option("i-2")
    assert field("film").inner_text() == "Polaroid SX-70"
    assert "i-Type" in field("also").inner_text()
    field("stock").select_option("itype")
    assert field("film").inner_text() == "Polaroid i-Type"
    field("second").select_option("wide-400")
    assert "4 × AA" in field("compare-power").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert field("pair-link").get_attribute("href") == "#i-2/wide-400"
    page.locator("input[type=checkbox]").first.check()
    field("price").fill("57.19")
    assert "57.19" not in page.url
    assert page.evaluate("localStorage.length + sessionStorage.length") == 0
    page.goto(url + "#mini-99/sq-6")
    page.wait_for_function("document.querySelector('#model').value === 'mini-99'")
    assert "NP-70S" in field("power").inner_text()
    assert field("second").input_value() == "sq-6"
    assert "CR2" in field("compare-power").inner_text()
    assert field("price").input_value() != "57.19"
    if width == 390:
        page.screenshot(path=str(ROOT / "browser-checks" / "compare.png"), full_page=True)
    page.emulate_media(media="print")
    assert field("buying").is_visible() and field("lookup").is_visible()
    assert field("search").is_hidden()
    page.emulate_media(media="screen")


def main():
    (ROOT / "browser-checks").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        shutil.copytree(ROOT / "dist", Path(temp) / "cameracabinet")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temp))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv("CAMERA_CHROMIUM"))
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.route("**/assets/tool-metrics.js", lambda route: route.fulfill(
                    content_type="application/javascript", body=""))
                url = f"http://127.0.0.1:{server.server_port}/cameracabinet/"
                requests = []
                page.on("request", lambda req: requests.append(req.url))
                for width in (1280, 820, 390, 320):
                    test_camera(page, url, width)
                assert not errors, errors
                assert not any("57.19" in req or "sx70" in req for req in requests)
                browser.close()
            print("Camera Cabinet passed at desktop, tablet and phone widths.")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
