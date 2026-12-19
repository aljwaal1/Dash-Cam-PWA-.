/* ExplApp reminders: device-only export, no account or background web service. */
(() => {
  'use strict';
  const leads = ['0','5','10','15','30','60'];
  const enc = new TextEncoder();
  const cleanTitle = title => String(title??'').replace(/[\u0000-\u001f\u007f-\u009f]+/g,' ').trim();
  const escapeText = value => value.replace(/[\\,;]/g, ch=>'\\'+ch);
  function fold(line) {
    let result='', bytes=0;
    for (const ch of line) {
      const size=enc.encode(ch).length;
      if (bytes+size>75) { result+='\r\n '; bytes=1; }
      result+=ch; bytes+=size;
    }
    return result;
  }
  const stamp = d => d.toISOString().replace(/[-:]/g,'').replace(/\.\d{3}Z$/,'Z');
  const pad = n => String(n).padStart(2,'0');
  function localDate(date,time) {
    const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date), t = /^(\d{2}):(\d{2})$/.exec(time);
    if (!d || !t || +d[1]<2000 || +d[1]>2099) throw Error('اختاري تاريخًا ووقتًا صالحين.');
    const [y,m,day,h,min] = [d[1],d[2],d[3],t[1],t[2]].map(Number);
    const value = new Date(y,m-1,day,h,min);
    if ([value.getFullYear(),value.getMonth()+1,value.getDate(),value.getHours(),value.getMinutes()].some((n,i)=>n!==[y,m,day,h,min][i])) throw Error('الوقت أو التاريخ غير متاح. اختاري موعدًا آخر.');
    return value;
  }
  function makeCalendar({title,date,time,lead,uid,now=new Date()}) {
    if (!leads.includes(lead)) throw Error('اختاري وقت تنبيه من القائمة.');
    const validTitle = cleanTitle(title);
    if (!validTitle || [...validTitle].length>120) throw Error('اكتبي عنوانًا للتذكير (120 حرفًا كحد أقصى).');
    if (!/^[A-Za-z0-9.-]{1,120}@explapp\.invalid$/.test(uid)) throw Error('تعذّر تجهيز التذكير. أعيدي فتح النموذج.');
    const start = localDate(date,time);
    if (start.getTime() - Number(lead)*60000 <= now.getTime()) throw Error('وقت التنبيه صار بالماضي. اختاري موعدًا أبعد أو تنبيهًا عند الموعد.');
    const end = new Date(start.getTime()+900000);
    const summary=escapeText(validTitle);
    return ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//ExplApp//iPhone Reminders 1//AR','CALSCALE:GREGORIAN','BEGIN:VEVENT','UID:'+uid,'DTSTAMP:'+stamp(now),
      'DTSTART:'+stamp(start),'DTEND:'+stamp(end),'SUMMARY:'+summary,
      'BEGIN:VALARM','ACTION:DISPLAY','TRIGGER:'+(lead==='0'?'PT0M':'-PT'+lead+'M'),'DESCRIPTION:'+summary,'END:VALARM','END:VEVENT','END:VCALENDAR'].map(fold).join('\r\n')+'\r\n';
  }
  if (typeof module==='object' && module.exports) module.exports={makeCalendar,localDate};
  if (typeof document==='undefined') return;

  const el=(tag,props={},...children)=> {
    const node=document.createElement(tag);
    for(const [k,v] of Object.entries(props)) if(k==='text') node.textContent=v; else node.setAttribute(k,v);
    node.append(...children); return node;
  };
  function construct(){
    const title=el('input',{id:'explapp-r-title',type:'text',maxlength:'120',required:''});
    const date=el('input',{id:'explapp-r-date',type:'date',min:'2000-01-01',max:'2099-12-31',required:'',dir:'ltr'});
    const time=el('input',{id:'explapp-r-time',type:'time',required:'',dir:'ltr'});
    const lead=el('select',{id:'explapp-r-lead'}, ...leads.map(i=>el('option',{value:i,text:i==='0'?'عند الموعد':'قبل الموعد بـ '+i+' دقيقة'})));
    const wrap=(input,label)=>el('label',{for:input.id},el('span',{text:label}),input);
    const summary=el('p',{class:'explapp-r-intro',id:'explapp-r-desc',text:'جهّزي موعدًا محليًا. التقويم يرسل التنبيه بعد إضافة الحدث، حتى لو أغلقتِ تطبيق الويب.'});
    const status=el('p',{id:'explapp-r-status',role:'status','aria-live':'polite'});
    const share=el('button',{id:'explapp-r-share',type:'button',text:'مشاركة ملف التقويم'});
    const download=el('button',{id:'explapp-r-download',type:'button',text:'تنزيل ملف .ics'});
    const copy=el('button',{id:'explapp-r-copy',type:'button',text:'نسخ تفاصيل الموعد'});
    const manual=el('textarea',{id:'explapp-r-manual',hidden:'',readonly:'','aria-label':'تفاصيل الموعد للنسخ اليدوي',rows:'4'});
    const clock=el('a',{id:'explapp-r-clock',class:'explapp-r-btn',href:'shortcuts://run-shortcut?name=ExplApp%20Alarm',text:'تشغيل اختصار المنبّه'});
    const openShortcuts=el('a',{href:'shortcuts://',class:'explapp-r-btn',text:'فتح تطبيق الاختصارات'});
    const clockTime=el('p',{id:'explapp-r-clock-time',class:'explapp-r-note'});
    const help=el('details',{class:'explapp-r-clock-help'},
      el('summary',{text:'منبّه تطبيق الساعة (اختياري)'}),
      clockTime,
      el('p',{text:'الساعة تضبط وقتًا لا تاريخًا. للموعد بتاريخ محدد، استخدمي التقويم.'}),
      el('p',{text:'مرة واحدة: في تطبيق الاختصارات، أنشئي اختصارًا باسم ExplApp Alarm. أضيفي إجراء «إنشاء منبّه» (Create Alarm)، واجعلي الوقت «اسأل في كل مرة» (Ask Each Time). عند تشغيله، أدخلي الوقت المعروض وتحققي من المنبّه في تطبيق الساعة. أو أضيفيه يدويًا من الساعة ← المنبّهات.'}),
      el('div',{class:'explapp-r-actions'},clock,openShortcuts));
    const close=el('button',{type:'button',class:'explapp-r-close','aria-label':'إغلاق نافذة التذكير',text:'×'});
    const fields=el('form',{class:'explapp-r-form',novalidate:''},wrap(title,'عنوان التذكير'),el('div',{class:'explapp-r-grid'},wrap(date,'التاريخ'),wrap(time,'الوقت')),wrap(lead,'التنبيه'),el('div',{class:'explapp-r-actions'},share,download,copy),status,manual);
    const dialog=el('dialog',{id:'explapp-reminder-dialog',class:'explapp-r-dialog',dir:'rtl','aria-labelledby':'explapp-r-heading','aria-describedby':'explapp-r-desc'},
      el('div',{class:'explapp-r-head'},el('h2',{id:'explapp-r-heading',text:'تذكير على الآيفون'}),close),summary,fields,
      el('p',{class:'explapp-r-note',text:'راجعي التنبيه داخل الحدث قبل حفظه. إذا لم يظهر خيار التقويم عند المشاركة، انسخي التفاصيل وأضيفيها يدويًا من تطبيق التقويم.'}),help);
    document.body.append(dialog);
    let last='', uid='', lastFile=null;
    let trigger=null;
    function resetMessage(){status.classList.remove('explapp-r-error');status.textContent=''; manual.hidden=true; manual.value='';}
    function updateClock() { clockTime.textContent=time.value ? 'الوقت المقترح: '+time.value+' (أدخليه داخل الاختصار أو في الساعة).' : 'اختاري الوقت أولًا.'; }
    const fail=error=>{ status.classList.add('explapp-r-error'); status.textContent=error.message||'حدث خطأ. جرّبي مرة أخرى.'; };
    function build(){
      resetMessage();
      const options={title:title.value,date:date.value,time:time.value,lead:lead.value};
      const key=JSON.stringify(options);
      if(key!==last || !uid){
        uid=(globalThis.crypto?.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2))+'@explapp.invalid';
        last=key;
      }
      const bytes=makeCalendar({...options,uid});
      const text=cleanTitle(options.title)+'\n'+options.date+' '+options.time+'\n'+(options.lead==='0'?'التنبيه عند الموعد':'التنبيه قبل '+options.lead+' دقيقة');
      lastFile=new File([bytes],'explapp-reminder.ics',{type:'text/calendar;charset=utf-8'});
      return {file:lastFile,text};
    }
    function save(file) {
      const url=URL.createObjectURL(file);
      const a=el('a',{href:url,download:file.name}); document.body.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
      status.textContent='الملف جاهز. لم يُضف حدث بعد؛ أضيفيه إلى التقويم وراجعي التنبيه.';
    }
    download.addEventListener('click',()=>{try{save(build().file)}catch(e){fail(e)}});
    share.addEventListener('click',async()=>{
      let file;
      try { file=build().file; } catch(e) { fail(e); return; }
      try {
        if(!navigator.share || !navigator.canShare?.({files:[file]})){ save(file); return; }
        await navigator.share({files:[file]});
        status.textContent='تم تسليم الملف للمشاركة. تأكدي من إضافة الحدث إلى التقويم.';
      } catch (e) {
        if(e?.name==='AbortError') status.textContent='أُغلقت المشاركة. لم يتغيّر التقويم.';
        else status.textContent='تعذّرت المشاركة. استخدمي تنزيل الملف أو نسخ التفاصيل.';
      }
    });
    copy.addEventListener('click',async()=>{
      let text;
      try{text=build().text}catch(e){fail(e);return;}
      try {
        await navigator.clipboard.writeText(text);
        status.textContent='تم نسخ التفاصيل. افتحي التقويم وأضيفي حدثًا جديدًا مع التنبيه.';
      } catch {
        manual.value=text;manual.hidden=false;manual.focus();manual.select();
        status.textContent='انسخي التفاصيل من الحقل وأضيفيها في التقويم.';
      }
    });
    fields.addEventListener('submit',e=>e.preventDefault());
    fields.addEventListener('input',()=>{resetMessage();updateClock()});
    close.addEventListener('click',()=>dialog.close());
    dialog.addEventListener('close',()=>{last='';uid='';lastFile=null;help.open=false;trigger?.focus?.();});
    clock.addEventListener('click',e=>{
      if(!time.value){e.preventDefault();fail(Error('اختاري وقتًا للمنبّه.'));time.focus();}
    });
    return source=>{
      if(dialog.open)return;
      trigger=source;
      const next=new Date(Math.ceil((Date.now()+3600000)/300000)*300000);
      title.value=(cleanTitle(source.dataset.reminderTitle)||'تذكير ExplApp').slice(0,120);
      date.value=next.getFullYear()+'-'+pad(next.getMonth()+1)+'-'+pad(next.getDate());
      time.value=pad(next.getHours())+':'+pad(next.getMinutes());lead.value='15';
      resetMessage();updateClock();dialog.showModal();
    };
  }
  let open;
  document.addEventListener('click',e=>{
    const target=e.target.closest?.('[data-explapp-reminder]');
    if(!target||target.disabled) return;
    e.preventDefault();(open ||= construct())(target);
  });
})();
