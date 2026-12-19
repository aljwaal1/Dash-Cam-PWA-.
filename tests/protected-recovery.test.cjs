'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../index.html'),'utf8');
const helpers=html.slice(html.indexOf('function syncControls(){'),html.indexOf('async function startCamera'));
const source=html.slice(html.indexOf('function togglePendingProtection(){'),html.indexOf('async function sharePending(){'));
function boot(rejectWrite=false,rejectRender=false){
 const elements=new Map(), el=id=>{if(!elements.has(id))elements.set(id,{setAttribute(k,v){this[k]=v;}});return elements.get(id);};
 const initial={blob:new Blob(['clip']),failed:true,protectOnSave:false,meta:{id:1,name:'test.webm',type:'video/webm'}};
 const writes=[];const announcements=[];
 const ctx=vm.createContext({navigator:{},pendingClip:initial,recording:false,cameraStream:{},capture:null,cameraStarting:false,Blob,$:el,
 toast:s=>announcements.push(s),dbPut:async(meta,blob,protect)=>{writes.push([meta,blob,protect]);if(rejectWrite)throw Error('quota');},
 renderClips:async()=>{if(rejectRender)throw Error('read failed');}
 });
 vm.runInContext(helpers+source+';syncControls();',ctx);
 return {el,ctx,writes,announcements,initial,run:s=>vm.runInContext(s,ctx)};
}
test('a recovery clip can be protected before retry and protection reaches the durable transaction',async()=>{
 const r=boot();assert.match(html,/id="protectPendingBtn"/);
 assert.equal(r.el('protectPendingBtn')['aria-pressed'],'false');
 r.run('togglePendingProtection()');
 assert.equal(r.el('protectPendingBtn')['aria-pressed'],'true');
 await r.run('persistPending()');
 assert.equal(r.writes[0][2],true);
 assert.equal(r.ctx.pendingClip,null);
 assert.equal(r.el('recoveryActions').hidden,true);
});
test('still out of storage: protected recovery blob remains available for another retry',async()=>{
 const r=boot(true);r.run('togglePendingProtection()');
 await r.run('persistPending()');
 assert.equal(r.ctx.pendingClip,r.initial);
 assert.equal(r.ctx.pendingClip.protectOnSave,true);
 assert.equal(r.el('recoveryActions').hidden,false);
 assert.match(r.el('recoveryStatus').textContent,/متاح مؤقتًا/);
});
test('library listing failure does not mark a durably saved clip as missing',async()=>{
 const r=boot(false,true);await r.run('persistPending()');
 assert.equal(r.ctx.pendingClip,null);
 assert.equal(r.el('recoveryActions').hidden,true);
 assert.match(r.el('cameraStatus').textContent,/تم حفظ الفيديو/);
 assert.ok(r.announcements.every(msg=>!msg.includes('لم يُحفظ')));
});
