const {test}=require('node:test'),assert=require('node:assert/strict'),{readFileSync}=require('node:fs'),vm=require('node:vm');
let html=readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const code=html.slice(html.indexOf('function filterClipRows('),html.indexOf('function showClipRows('));
const date=(d,h)=>new Date(2026,11,d,h||0);
const rows=[{id:1,created:date(19,11).toISOString()},{id:2,created:date(13).toISOString(),protected:true},{id:3,created:date(12).toISOString(),interrupted:true},{id:4,created:'bad',protected:true},{id:5,created:date(20).toISOString()}];
const ids=(filter,period)=> Array.from(vm.runInNewContext(code+';filterClipRows(rows,filter,period,now)',{rows,filter,period,now:date(19,18)}),c=>c.id);
test('compare complete local dates without conflating a date filter and protection state',()=>{
 assert.deepEqual(ids('all','today'),[1]);
 assert.deepEqual(ids('all','week'),[1,2]);
 assert.deepEqual(ids('protected','week'),[2]);
 assert.deepEqual(ids('protected','all'),[2,4]);
});
