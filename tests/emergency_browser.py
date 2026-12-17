"""Record on mock camera and protect atomically before writing."""
import os, threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parents[1])) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM_BIN'],args=['--no-sandbox','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
        context=browser.new_context(viewport={'width':320,'height':740},is_mobile=True,has_touch=True)
        context.grant_permissions(['camera'])
        page=context.new_page()
        page.on('dialog',lambda d:d.accept())
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        expect(page.locator('#protectRecordingBtn')).to_be_disabled(timeout=1500)
        page.locator('#cameraBtn').click()
        page.locator('#recordBtn').click()
        page.locator('#protectRecordingBtn').click()
        expect(page.locator('#protectRecordingBtn')).to_have_attribute('aria-pressed','true')
        page.wait_for_timeout(1300)
        page.locator('#stopBtn').click()
        page.wait_for_function("document.querySelector('#cameraStatus').textContent.includes('تم حفظ')")
        page.locator('[data-tab=clips]').click()
        expect(page.locator('.clipItem .protectedBadge')).to_have_count(1)
        expect(page.locator('[data-delete]')).to_be_disabled()
        page.reload()
        page.locator('[data-tab=clips]').click()
        expect(page.locator('.clipItem .protectedBadge')).to_have_count(1)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        browser.close()
print('Dash: active recording emergency protection survives save/reload and disables deletion')
