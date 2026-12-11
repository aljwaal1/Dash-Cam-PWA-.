"""Protecting an important clip survives reload and bulk cleanup."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from os import environ
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parents[1])) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p, TemporaryDirectory() as safari_profile:
        width=int(environ.get('WIDTH','320'))
        profile={'viewport':{'width':width,'height':740},'is_mobile':True,'has_touch':True}
        if 'WEBKIT_BIN' in environ:
            # Persistent WebKit context is required for Blob backing files in WPE.
            context=p.webkit.launch_persistent_context(safari_profile,executable_path=environ['WEBKIT_BIN'],**profile)
            page=context.pages[0]
        else:
            browser=p.chromium.launch(executable_path=environ.get('CHROMIUM_BIN','/usr/bin/chromium'), args=['--no-sandbox'])
            page=browser.new_page(**profile)
        origin=f'http://127.0.0.1:{server.server_port}'
        page.route('**/v1-fixture',lambda route:route.fulfill(body='<body>v1</body>',content_type='text/html'))
        page.goto(origin+'/v1-fixture')
        page.evaluate("""()=>new Promise((resolve,reject)=>{
          const request=indexedDB.open('dashcam_iphone_db',1);
          request.onupgradeneeded=()=>request.result.createObjectStore('clips',{keyPath:'id'});
          request.onerror=()=>reject(request.error);
          request.onsuccess=()=>{
            const db=request.result, tx=db.transaction('clips','readwrite'), store=tx.objectStore('clips');
            const created=new Date().toISOString();
            store.put({id:101,created,size:7,name:'keep.webm',blob:new Blob(['keep me'])});
            store.put({id:102,created,size:9,name:'remove.webm',blob:new Blob(['remove me'])});
            tx.oncomplete=()=>{db.close();resolve()};
            tx.onabort=()=>reject(tx.error);
          };
        })""")
        page.goto(origin+'/')
        page.locator('[data-tab=clips]').click()
        page.wait_for_function("document.querySelectorAll('.clipItem').length===2")
        assert page.locator('[data-protect="101"]').count()==1
        assert page.evaluate("async()=> (await getClip(101)).blob.text()")=='keep me'
        page.locator('[data-protect="101"]').click()
        page.locator('[data-protect="101"][aria-pressed=true]').wait_for()
        assert page.locator('[data-delete="101"]').is_disabled()
        page.reload()
        page.locator('[data-tab=clips]').click()
        page.locator('[data-protect="101"][aria-pressed=true]').wait_for()
        page.locator('#clipFilter').select_option('protected')
        assert page.locator('.clipItem').count()==1
        assert page.locator('#clearClips').is_disabled()
        page.locator('#clipFilter').select_option('all')
        page.on('dialog',lambda dialog: dialog.accept())
        # A second tab's later save wasn't in the confirmation's list.
        page.evaluate("""async()=>dbPut({id:103,created:new Date().toISOString(),size:3},new Blob(['new']))""")
        page.locator('#clearClips').click()
        page.wait_for_function("document.querySelectorAll('.clipItem').length===2 && !document.querySelector('[data-delete=\"102\"]')")
        assert page.evaluate("async()=> (await getClip(101)).blob.text()")=='keep me'
        assert page.evaluate("async()=> (await getClip(103)).blob.text()")=='new'
        # Simulate another tab protecting a row after the list was rendered.
        page.evaluate("async()=>dbSetProtection(103,true)")
        page.locator('[data-delete="103"]').click()
        page.locator('[data-protect="103"][aria-pressed=true]').wait_for()
        assert page.evaluate("async()=> (await getClip(103)).blob.text()")=='new'
        page.locator('[data-protect="101"]').click()
        page.locator('[data-protect="101"][aria-pressed=false]').wait_for()
        page.locator('[data-delete="101"]').click()
        page.wait_for_function("document.querySelectorAll('.clipItem').length===1")
        assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
        print('Dash Cam: protect/filter/reload, guarded single and bulk deletion, no deletion of unseen clips, unlock, no overflow')
