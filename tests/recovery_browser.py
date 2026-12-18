"""Failed-write recovery on a phone, using a real mock-camera recording."""
import os, threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=root.parent)) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM_BIN'],args=['--no-sandbox','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
        base=f'http://127.0.0.1:{server.server_port}/{root.name}/'
        for width in (320,390):
            context=browser.new_context(viewport={'width':width,'height':770},is_mobile=True,has_touch=True,accept_downloads=True)
            context.grant_permissions(['camera'])
            context.add_init_script("""
              (() => {
                const add=IDBObjectStore.prototype.add;
                IDBObjectStore.prototype.add=function(...args){
                  if(this.name==='clips'&&window.rejectClipWrite)throw new DOMException('Full','QuotaExceededError');
                  return add.apply(this,args);
                };
                Object.defineProperty(navigator,'canShare',{value:args=>args.files?.[0]?.size>0});
                Object.defineProperty(navigator,'share',{value:async args=>{
                  window.shared={size:args.files[0].size,name:args.files[0].name,gesture:navigator.userActivation.isActive};
                  if(window.cancelShare)throw new DOMException('cancelled','AbortError');
                }});
              })();
            """)
            page=context.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(base)
            page.wait_for_function('!!navigator.serviceWorker.controller')
            context.set_offline(True)
            page.reload()
            page.locator('#cameraBtn').click()
            page.evaluate('window.rejectClipWrite=true;window.cancelShare=true')
            page.locator('#recordBtn').click()
            page.locator('#protectRecordingBtn').click()
            page.wait_for_timeout(1300)
            page.locator('#stopBtn').click()
            expect(page.locator('#cameraStatus')).to_contain_text('تعذر الحفظ')
            expect(page.locator('#recordBtn')).to_be_disabled()
            page.get_by_role('button',name='مشاركة نسخة المقطع').click(timeout=3000)
            expect(page.locator('#recoveryStatus')).to_contain_text('أُغلقت المشاركة')
            assert page.evaluate('shared.size>1000 && shared.gesture')
            with page.expect_download() as download:
                page.locator('#downloadRecoveryBtn').click()
            assert Path(download.value.path()).stat().st_size>1000
            expect(page.locator('#recoveryStatus')).to_contain_text('تأكّد')
            release=page.get_by_role('button',name='متابعة دون حفظ')
            expect(release).to_be_visible()
            page.once('dialog',lambda dialog:dialog.dismiss())
            release.click()
            expect(page.locator('#recordBtn')).to_be_disabled()
            page.evaluate('window.rejectClipWrite=false')
            page.locator('#retrySaveBtn').click()
            expect(page.locator('#recoveryActions')).to_be_hidden()
            page.locator('[data-tab=clips]').click()
            expect(page.locator('.clipItem .protectedBadge')).to_have_count(1)

            page.locator('[data-tab=home]').click()
            page.evaluate('window.rejectClipWrite=true;window.cancelShare=false')
            page.locator('#recordBtn').click()
            page.wait_for_timeout(1300)
            page.locator('#stopBtn').click()
            expect(page.locator('#cameraStatus')).to_contain_text('تعذر الحفظ')
            page.get_by_role('button',name='مشاركة نسخة المقطع').click()
            expect(page.locator('#recoveryStatus')).to_contain_text('تأكّد')
            page.once('dialog',lambda dialog:dialog.accept())
            release.click()
            expect(page.locator('#recoveryActions')).to_be_hidden()
            expect(page.locator('#recordBtn')).to_be_enabled()
            page.locator('[data-tab=clips]').click()
            expect(page.locator('.clipItem .protectedBadge')).to_have_count(1)
            assert not errors,errors
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
            print(f'PASS {width}px offline: failed save shares or downloads with no automatic discard; protected retry and explicit release work')
            context.close()
        browser.close()
