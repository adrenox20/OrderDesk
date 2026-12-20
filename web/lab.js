'use strict';
async function comparison(){
 const reports=await api('intent');
 if(reports.length!==2)return;
 const [base,tuned]=reports;
 if(base.rows.some((r,i)=>r.message!==tuned.rows[i]?.message))return;
 const wrapper=document.createElement('section');wrapper.className='panel evaluation';
 $('metrics').before(wrapper);
 const box=add(wrapper,'details','');add(box,'summary','Earlier experiment · multilingual intent recognition');
 add(box,'p','36 synthetic messages, six intents, no workflow corrections. Each language has 12 examples. Review the disagreements below.','muted small');
 const grid=add(box,'div','','metrics');
 for(const lang of ['All','English','Hinglish','Hindi']){
   const n=add(grid,'div','','metric');add(n,'span',lang);
   const scores=reports.map(r=>r.rows.filter(x=>(lang==='All'||x.language===lang)&&x.correct).length);
   add(n,'strong',scores.join(' → '));add(n,'small','Correct out of '+(lang==='All'?36:12));
 }
 const details=add(box,'details','','case');add(details,'summary','Inspect all paired predictions');
 base.rows.forEach((v,i)=>{const t=tuned.rows[i];const n=add(details,'div','','case-content');
 add(n,'strong',v.message);add(n,'p',v.language+' · expected '+v.expected+' · original '+v.prediction+' → adapter '+t.prediction,v.correct&&t.correct?'':'failure')});
 add(box,'p','Workflow regression results below include rules, tool calls and retrieval. Version 3 reuses previously inspected cases.','small muted')
}
comparison().catch(()=>{});
if(window.speechSynthesis){
 const play=add(document.querySelector('.suggestions'),'button','Read reply aloud');
 play.onclick=()=>{
 const voices=speechSynthesis.getVoices().filter(v=>v.localService&&v.lang.startsWith('en'));
 if(!voices.length){$('progress').textContent='No local English voice installed.';return}
 if(speechSynthesis.speaking){speechSynthesis.cancel();return}
 const text=document.querySelectorAll('#messages .assistant');
 if(!text.length)return;
 const speech=new SpeechSynthesisUtterance([...text[text.length-1].childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join(' '));
 speech.voice=voices[0];speech.onstart=()=>play.textContent='Stop reading';speech.onend=speech.onerror=()=>play.textContent='Read reply aloud';speechSynthesis.speak(speech)
 };
 speechSynthesis.getVoices();
}

async function showBenchmark() {
 const box = $('benchmark');
 const [total, ...groups] = await api('benchmark');
 add(box, 'span', 'COLAB  /  V6  ·  SAVED RUN', 'eyebrow');
 add(box, 'h2', 'How often did the first reply pass?');
 const grid = add(box, 'div', '', 'metrics');
 for (const [key, title] of [['v5','v5'], ['weights_only','New weights only'], ['v6','Full v6']]) {
   const cell = add(grid, 'div', '', 'metric');
   add(cell, 'span', title);
   add(cell, 'strong', (100 * total[key] / total.total).toFixed(1) + '%');
   add(cell, 'small', total[key] + ' of ' + total.total);
 }
 add(box, 'p', 'The same 500 support messages were scored at each step. Handoffs and unsupported requests made up 302 cases. Labels lack independent human review. This sample does not estimate live resolution rates.', 'small muted');
 const detail = add(box, 'details', '', 'case');
 add(detail, 'summary', 'Compare all six intents');
 const table = add(detail, 'table', '', 'scores');
 const header = add(table, 'tr', '');
 for (const h of ['Intent','v5','v6','Change']) add(header,'th',h);
 for (const row of groups) {
   const line = add(table,'tr','');
   add(line,'th',row.label);
   for (const key of ['v5','v6']) add(line,'td',row[key]+'/'+row.total);
   const delta = row.v6 - row.v5;
   add(line,'td',(delta>0?'+':'')+delta,delta<0?'failure':'');
 }
 add(box,'p','Tracking lost four passes and returns lost one. The scenario runs below use synthetic orders and are scored separately.', 'small');
}
showBenchmark().catch(() => { $('benchmark').textContent = 'Saved v6 comparison unavailable.'; });
