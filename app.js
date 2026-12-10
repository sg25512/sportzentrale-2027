'use strict';
const $=id=>document.getElementById(id);
const fmt=(locale,opts)=>new Intl.DateTimeFormat(locale,{timeZone:'Europe/Berlin',...opts});
const dayFormat=fmt('sv-SE',{year:'numeric',month:'2-digit',day:'2-digit'});
const timeFormat=fmt('de-DE',{hour:'2-digit',minute:'2-digit'});
const dateLabel=fmt('de-DE',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
const today=dayFormat.format(new Date());
const noon=d=>new Date(d+'T12:00:00Z');
const shift=(d,n)=>new Date(noon(d).valueOf()+n*86400000).toISOString().slice(0,10);
const monday=shift(today,-((noon(today).getUTCDay()+6)%7));
const periods={'Heute':[today,today],'Morgen':[shift(today,1),shift(today,1)],'Diese Woche':[monday,shift(monday,6)],'Wochenende':[shift(monday,5),shift(monday,6)],'Nächste Woche':[shift(monday,7),shift(monday,13)],'Dieser Monat':[today.slice(0,7)+'-01',today.slice(0,7)+'-31'],'Dieses Jahr':[today.slice(0,4)+'-01-01',today.slice(0,4)+'-12-31'],'Langzeit':[String(Math.max(2028,Number(today.slice(0,4))+2))+'-01-01','9999'],'Alle':[today,'9999']};
let period='Alle',limit=60,month=today.slice(0,7),records=[],coverage=[];
function node(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n}
function options(id,values){const sel=$(id);sel.replaceChildren(new Option('Alle',''));for(const v of [...new Set(values.filter(Boolean))].sort())sel.add(new Option(v,v))}
function dateOf(e){return e.start.length===10?e.start:dayFormat.format(new Date(e.start))}
function highlight(e){return e.favorite||/finale|final\b|derby/i.test(e.title)||e.areas.some(n=>[7,8,18,30,31].includes(n))||e.areas.includes(22)&&/^race /i.test(e.title)}
function present(e){
 const card=node('details'),head=node('summary');head.append(node('time',e.time||'Offen'),node('strong',(e.favorite?'★ ':'')+e.title),node('small',e.competition+(e.location?' · '+e.location:'')));card.append(head);
 card.addEventListener('toggle',()=>{if(!card.open||card.children.length>1)return;
 const info=[e.round?'Runde / Spieltag '+e.round:'',e.season,e.description,e.location?'Ort · '+e.location:'Ort nicht verifiziert',e.zone&&e.time?'Ortszeit · '+new Intl.DateTimeFormat('de-DE',{timeZone:e.zone,timeStyle:'short'}).format(new Date(e.start)):'',e.end?'Ende · '+(e.end.length===10?dateLabel.format(noon(shift(e.end,-1))):dateLabel.format(new Date(e.end))+' '+timeFormat.format(new Date(e.end))):'',({'CANCELLED':'Abgesagt','TENTATIVE':'Vorläufig','CONFIRMED':'Bestätigt'})[e.status],...['DE','TR','GB','US'].map(k=>k+' · '+(e.tv?.[k]?.join(', ')||'Übertragung nicht verifiziert'))];card.append(node('p',info.filter(Boolean).join('\n')));const a=node('a','Offizielle Quelle ↗');a.href=e.source;card.append(a)
 });return card
}
function draw(){
 const [first,last]=periods[period],q=$('query').value.trim().toLocaleLowerCase(),fav=$('fav').value,day=$('day').value;
 let result=records.filter(e=>e.day<=last&&e.last>=first&&(!q||e.search.includes(q))&&(!$('sport').value||e.sport===$('sport').value)&&(!$('comp').value||e.competition===$('comp').value)&&(!$('tv').value||Object.values(e.tv||{}).flat().includes($('tv').value))&&(!fav||(fav==='fav'?e.favorite:fav==='high'?highlight(e):e.areas.some(n=>(fav==='clubs'?[2,3,4,5]:[1,12]).includes(n))))&&(!day||e.day<=day&&e.last>=day)&&(!$('hour').value||e.time&&e.time>=$('hour').value)&&(!$('status').value||e.status===$('status').value)&&(! $('country').value||((e.country||'')+' '+(e.location||'')).toLocaleLowerCase().includes($('country').value.toLocaleLowerCase())));
 const cal=$('view').value==='month';$('monthbar').hidden=!cal;$('calendar').replaceChildren();if(cal){
 $('monthname').textContent=fmt('de-DE',{month:'long',year:'numeric'}).format(noon(month+'-01'));
 for(const label of ['Mo','Di','Mi','Do','Fr','Sa','So'])$('calendar').append(node('b',label));
 for(let n=0;n<(noon(month+'-01').getUTCDay()+6)%7;n++)$('calendar').append(node('span'));
 for(let d=month+'-01';d.startsWith(month);d=shift(d,1)){let n=result.filter(e=>e.day<=d&&e.last>=d).length;const btn=node('button',String(+d.slice(-2)));btn.append(node('small',n+'×'));btn.onclick=()=>{$('day').value=d;draw()};$('calendar').append(btn)}
 result=result.filter(e=>e.day<=month+'-31'&&e.last>=month+'-01')}
 $('count').textContent=result.length+' Termine';const list=$('events');list.replaceChildren();let prev;
 for(const e of result.slice(0,limit)){if(prev!==e.day){list.append(node('h3',dateLabel.format(noon(e.day))));prev=e.day}list.append(present(e))}
 if(!result.length)list.append(node('p','Für diese Auswahl sind keine Termine gespeichert.'));$('load').hidden=result.length<=limit
}
async function load(path){const r=await fetch(path,{cache:'no-cache'});if(!r.ok)throw Error(path);return r.json()}
async function init(){
 const [events,report]=await Promise.all([load('data/events.json'),load('data/coverage.json')]);coverage=report.areas;
 records=events.map(e=>({...e,day:dateOf(e),last:e.end?(e.end.length===10?shift(e.end,-1):dayFormat.format(new Date(e.end))):dateOf(e),time:e.start.length===10?'':timeFormat.format(new Date(e.start)),search:[e.title,e.home,e.away,e.sport,e.competition,e.location,e.round,e.description].join(' ').toLocaleLowerCase()})).sort((a,b)=>a.day.localeCompare(b.day)||a.time.localeCompare(b.time)||a.title.localeCompare(b.title));
 $('today').textContent=dateLabel.format(noon(today));$('summary').textContent=records.filter(e=>e.day<=today&&e.last>=today).length+' Termine heute · Uhrzeiten für Berlin';
 options('sport',records.map(e=>e.sport));options('comp',records.map(e=>e.competition));options('tv',records.flatMap(e=>Object.values(e.tv||{}).flat()));
 for(const key of Object.keys(periods)){const btn=node('button',key);btn.setAttribute('aria-pressed',String(key===period));btn.onclick=()=>{period=key;limit=60;$('day').value='';month=periods[key][0].slice(0,7);for(const b of $('periods').children)b.setAttribute('aria-pressed',String(b===btn));draw()};$('periods').append(btn)}
 for(const e of coverage)$('areas').append(node('p',e.id+' · '+e.name+' — '+e.stored+' Termine · '+e.status));
 $('update').textContent='Prüfstand · '+new Date(report.checked).toLocaleString('de-DE',{timeZone:'Europe/Berlin'})+' Uhr (Berlin)';
 $('controls').oninput=()=>{limit=60;draw()};$('load').onclick=()=>{limit+=100;draw()};
 for(const [id,n] of [['prev',-1],['next',1]])$(id).onclick=()=>{const d=noon(month+'-01');d.setUTCMonth(d.getUTCMonth()+n);month=d.toISOString().slice(0,7);$('day').value='';draw()};
 $('theme').value=localStorage.getItem('theme')||'system';const theme=()=>{document.documentElement.style.colorScheme=$('theme').value==='system'?'light dark':$('theme').value;localStorage.setItem('theme',$('theme').value)};$('theme').onchange=theme;theme();draw()
}
init().catch(()=>{$('summary').textContent='Spielplan konnte nicht geladen werden. Bitte Seite erneut öffnen.'});

load('data/bulletin.json').then(b=>{
 const news=$('news');
 const fresh=b.checked && Math.abs(Date.now()-Date.parse(b.checked))<10*60000;
 news.append(node('p',fresh && b.live.length?'NBA-Spielstände · Stand '+timeFormat.format(new Date(b.checked)):'Derzeit liegen keine aktuellen Live-Spielstände vor.'));
 if(fresh)for(const e of b.live)news.append(node('p',e.title+' · '+e.score));
 for(const item of b.news){const p=node('p'),a=node('a',item.title);a.href=item.url;p.append(node('small',dayFormat.format(new Date(item.date))+' · NBA · '),a);news.append(p)}
}).catch(()=>{$('news').textContent='Nachrichten derzeit nicht verfügbar.'});
