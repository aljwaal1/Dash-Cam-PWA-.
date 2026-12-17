"""Run: python3 tests/lifecycle_browser.py (local Chromium mock camera and Playwright)."""
from pathlib import Path
from os import environ
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

with ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=Path(__file__).resolve().parents[1])) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=environ.get('CHROMIUM_BIN','/usr/bin/chromium'),args=['--no-sandbox','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
        context=browser.new_context(viewport={'width':320,'height':740},is_mobile=True,has_touch=True,accept_downloads=True)
        context.grant_permissions(['camera','microphone'])
        page=context.new_page()
        page.add_init_script("""window.mock={cleared:0,hidden:false};
Object.defineProperty(document,'visibilityState',{get:()=>mock.hidden?'hidden':'visible'});
Object.defineProperty(navigator,'geolocation',{value:{watchPosition(f){mock.fix=f;return 1},clearWatch(){mock.cleared++}}});
window.hide=()=>{mock.hidden=true;document.dispatchEvent(new Event('visibilitychange'));};
window.restore=()=>{mock.hidden=false;document.dispatchEvent(new Event('visibilitychange'));};
""")
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        assert page.locator('#speedNowHero').inner_text() == '—', 'no fix is not a measured zero'
        preview=page.locator('.previewWrap').bounding_box()
        assert 1.72 < preview['width']/preview['height'] < 1.83
        page.locator('#cameraBtn').click()
        page.locator('#recordBtn').click()
        page.wait_for_timeout(1450)
        page.evaluate('hide();restore()')
        page.wait_for_function("document.querySelectorAll('.clipItem').length === 1")
        assert page.evaluate('mock.cleared') == 1
        assert 'انقطاع' in page.locator('.clipMeta').inner_text()
        assert page.locator('#recordBtn').is_disabled()
        page.locator('[data-tab=clips]').click()
        page.locator('[data-download]').click()
        with page.expect_download() as dl:
            page.locator('#exportDownload').click()
        assert dl.value.path().stat().st_size > 1000
        page.reload()
        page.locator('[data-tab=clips]').click()
        page.wait_for_function("document.querySelectorAll('.clipItem').length === 1")
        assert page.locator('#clipsList video[src]').count()==0, 'No eager playback sources'
        page.locator('[data-preview]').click()
        video=page.locator('#clipsList video[src]')
        video.wait_for()
        page.wait_for_function("document.querySelector('#clipsList video').videoWidth > 0")
        assert video.count()==1
        page.locator('[data-preview]').click()
        assert video.count()==0
        page.locator('[data-preview]').click()
        video.wait_for()
        page.evaluate('hide();restore()')
        assert video.count()==0
        for width in (320,390,844):
            page.set_viewport_size({'width':width,'height':740 if width<844 else 390})
            for tab in ('home','clips','settings'):
                page.locator(f'[data-tab={tab}]').click()
                assert page.evaluate('document.documentElement.scrollWidth === innerWidth'), (width,tab)
        print('Dash capture, interruption, download, reload, and 9 viewport/tab checks passed')
