'use strict';
async function comparison(){
 const reports=await api('intent');
 if(reports.length!==2)return;
 const [base,tuned]=reports;
 if(base.rows.some((r,i)=>r.message!==tuned.rows[i]?.message))return;
 const box=document.createElement('section');box.className='panel evaluation';
 $('metrics').before(box);
 add(box,'h3','Intent recognition · original vs LoRA');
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
