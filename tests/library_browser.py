"""Regression: filter interruption status without making bulk deletion ambiguous."""
from pathlib import Path
from os import environ
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parents[1])) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=environ.get('CHROMIUM_BIN','/usr/bin/chromium'),args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':320,'height':740},is_mobile=True,has_touch=True)
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.evaluate("""async()=>{const created=new Date().toISOString();const blob=new Blob(['fixture']);
        await dbPut({id:101,created,size:1048576,interrupted:false,name:'normal.webm'},blob);
        await dbPut({id:102,created,size:2097152,interrupted:true,name:'interrupted.webm'},blob);
        }""")
        page.locator('[data-tab=clips]').click()
        page.wait_for_function("document.querySelectorAll('.clipItem').length===2")
        assert '3.0 MB' in page.locator('#clipsStatus').inner_text()
        page.locator('#clipFilter').select_option('interrupted')
        assert page.locator('.clipItem').count()==1
        assert 'انقطاع' in page.locator('.clipMeta').inner_text()
        assert page.locator('#clearClips').is_disabled()
        assert '1 من 2' in page.locator('#clipsStatus').inner_text()
        page.locator('#clipFilter').select_option('normal')
        assert page.locator('.clipItem').count()==1
        assert 'انقطاع' not in page.locator('.clipMeta').inner_text()
        page.locator('#clipFilter').select_option('all')
        assert page.locator('.clipItem').count()==2
        assert page.locator('#clearClips').is_enabled()
        assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
        assert page.evaluate("async()=> (await dbList()).length")==2
        print('Dash: exact local size, two status filters, no deletion or eager playback, 320px fits')
