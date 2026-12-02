"""Exercise the actual Beemo window and Pi terminal in a temporary browser session."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from playwright.async_api import async_playwright

sys.path.insert(0, os.getcwd())
from integrations.voicechat import window


async def check():
    ready = asyncio.get_running_loop().create_future()
    results = Path(os.environ["ME3_CLIENT_HOME"]) / ".local/windows-frontend"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with (folder / "lock").open("w+") as lock, patch.object(window, "open_window",
                lambda url, _: ready.set_result(url)), patch.object(window, "LOCAL", folder), \
                patch.object(window, "print", lambda *_args, **_kwargs: None, create=True):
            host = asyncio.create_task(window.serve(sys.argv[1:], folder, lock))
            try:
                url = await asyncio.wait_for(ready, 15)
                async with async_playwright() as playwright:
                    browser = await playwright.chromium.launch(channel="chrome")
                    page = await browser.new_page(viewport={"width":1000,"height":720})
                    await page.goto(url)
                    await page.locator("#pref-done").click()
                    await page.locator("#inspect").click()
                    await page.locator("#files").click()
                    cnn = page.locator('#file-tree button[data-path$="/cnn"]')
                    await cnn.hover()
                    await page.locator('#file-tree button[data-path$="/slides"]').hover()
                    await page.locator('#file-tree button[data-path$="/cnn.pdf"]').hover()
                    await page.locator("#file-preview h3").wait_for()
                    assert not await page.locator("#file-inputs section").count()
                    await page.locator("#console").click()
                    terminal = page.locator(".xterm-helper-textarea")
                    await terminal.focus()
                    question = "Why do the orange dots spread out in the CNN receptive field?"
                    await page.keyboard.type(question)
                    await page.keyboard.press("Enter")
                    await page.locator("#files").click()
                    await page.locator("#file-inputs section").first.wait_for(timeout=120000)
                    image = page.locator("#file-inputs img").first
                    await image.scroll_into_view_if_needed()
                    await image.evaluate("(img) => img.decode()")
                    assert await image.evaluate("(img) => img.naturalWidth > 0")
                    await page.get_by_role("heading",name="Voice agent input").wait_for(timeout=120000)
                    assert "cnn.pdf, p. 8" in await page.locator("#file-inputs").inner_text()
                    await page.screenshot(path=results / "files-desktop.png")
                    await page.set_viewport_size({"width":390,"height":670})
                    assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    await page.screenshot(path=results / "files-mobile.png")
                    print("Browser passed: browse, file preview, grounded Pi turn, supplied image, desktop and mobile.")
                    await browser.close()
            finally:
                host.cancel()
                await asyncio.gather(host, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(check())
