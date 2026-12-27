'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const shapes={
  globe:'<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.5c-5.8 5-5.8 14 0 19 5.8-5 5.8-14 0-19Z"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
  win:'<path fill="currentColor" stroke="none" d="M2 3.8 10.4 2.6v8.7H2zM12 2.4 22 1v10.3H12zM2 12.8h8.4v8.6L2 20.2zm10 0h10V23l-10-1.4z"/>',
  play:'<path d="M6.5 4.8a1 1 0 0 1 1.5-.9L20 11.1a1 1 0 0 1 0 1.8L8 20.1a1 1 0 0 1-1.5-.9Z" stroke="none" fill="currentColor"/>',
  close:'<path d="M6 6l12 12M6 18 18 6"/>',menu:'<path d="M2 8h20M2 16h20"/>',
  chart:'<path d="M3 19V9m6 10V4m6 15v-7m6 7V7" stroke-width="2.6"/>',
  replay:'<circle cx="12" cy="12" r="9.5"/><path fill="currentColor" stroke="none" d="M9.6 7.7v8.6L16.8 12Z"/>',
  grid:'<path d="M4 2.5h16a1.5 1.5 0 0 1 1.5 1.5v16a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 20V4A1.5 1.5 0 0 1 4 2.5ZM9 3v18m6-18v18M3 9h18M3 15h18"/>',
  layers:'<path d="m12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
  target:'<circle cx="12" cy="12" r="9.6"/><circle cx="12" cy="12" r="5.6"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/>'
};
const ico=(k,n=18)=>`<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shapes[k]}</svg>`;
const tr=(a,b)=>lang==='ru'?a:b;
let lang='ru';
try{lang=localStorage.getItem('feltarc-lang')==='en'?'en':'ru'}catch{}
const modules=['Tracker','Replayer','Range Lab','Strategy Lab','Trainer'],glyphs=['chart','replay','grid','layers','target'];
const release='https://github.com/Saliall/mbr-tracker/releases/tag/mbr-ui-test-v0.3.0-beta.1-test.4';
const logo=()=>`<a href="#home" class="brand" aria-label="Feltarc"><img alt="" src="assets/mark.svg" width="34" height="34">Feltarc</a>`;
const language=()=>`<button data-action="language" class="language" aria-label="${tr('Switch to English','Переключить на русский')}" title="${tr('Switch to English','Переключить на русский')}">${ico('globe',17)} ${lang.toUpperCase()}</button>`;
function chrome(){
  document.documentElement.lang=lang;
  document.title=tr('Feltarc — Покерная аналитика','Feltarc — Poker analysis software');
  $('#skip').textContent=tr('К демо','Skip to demo');
  $('#head').innerHTML=`<div class="wrap bar">${logo()}<nav id="nav"><a href="#studio">${tr('Платформа','Platform')}</a><a href="#local">${tr('Приватность','Privacy')}</a><a href="#road">${tr('Планы','Roadmap')}</a><a href="#faq">FAQ</a></nav><div class="right">${language()}<a class="btn small snow" href="${release}" target="_blank" rel="noopener">${ico('download',16)}${tr('Скачать','Download')}</a><button data-action="menu" id="burger" aria-controls="nav" aria-expanded="false" aria-label="${tr('Меню','Menu')}">${ico('menu',22)}</button></div></div>`;
  $('#hero').innerHTML=`<div class="pitch">
    <div class="eyebrow">${tr('Покерная аналитика','Poker analytics')}</div>
    <h1>${tr('Ваша игра','Your game')}<br><span>${tr('в деталях','in focus')}</span><b>.</b></h1>
    <p>${tr('Разбирайте раздачи, исследуйте диапазоны и тренируйте решения в одном приложении для Windows.','Review hands, explore ranges and practise your decisions in one desktop app for Windows.')}</p>
    <div class="actions"><a href="#studio" class="btn mint" data-start>${ico('play',18)}${tr('Открыть демо','Try the demo')}</a><a class="btn glass" href="${release}" target="_blank" rel="noopener">${ico('win',17)}${tr('Скачать для Windows','Download for Windows')}</a></div>
  </div>`;
}
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
function toStudio(){document.querySelector('#studio').scrollIntoView({block:'start',behavior:reduced.matches?'instant':'smooth'})}
function closeNav(){
  $('#nav').classList.remove('open');$('#burger').setAttribute('aria-expanded','false');$('#burger').innerHTML=ico('menu',22);
}
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeNav()});
document.addEventListener('click',e=>{
  let el=e.target.closest('button,a');
  if(el?.id==='burger'){
    const open=$('#nav').classList.toggle('open');el.setAttribute('aria-expanded',open);el.innerHTML=ico(open?'close':'menu',22);return
  }
  if($('#nav').classList.contains('open'))closeNav();
  if(!el)return;
  if(el.dataset.action==='language'){
    lang=lang==='ru'?'en':'ru';try{localStorage.setItem('feltarc-lang',lang)}catch{}
    init();return
  }
});
function init(){
  chrome();
  $('#studio').innerHTML=`<div class="console"><div class="tabs">${modules.map((m,i)=>`<span>${ico(glyphs[i],20)}${m}</span>`).join('')}</div></div>`;
}
init();
