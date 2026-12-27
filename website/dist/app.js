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
const binary=release.replace('/tag/','/download/')+'/MBRTrackerTest.exe';
const logo=()=>`<a href="#home" class="brand" aria-label="Feltarc"><img alt="" src="assets/mark.svg" width="34" height="34">Feltarc</a>`;
const language=()=>`<button data-action="language" class="language" aria-label="${tr('Switch to English','Переключить на русский')}" title="${tr('Switch to English','Переключить на русский')}">${ico('globe',17)} ${lang.toUpperCase()}</button>`;
function chrome(){
  document.documentElement.lang=lang;
  document.title=tr('Feltarc — Покерная аналитика','Feltarc — Poker analysis software');
  $('meta[name=description]').content=tr("Feltarc — разбор покерных раздач, диапазоны, стратегии и тренировки после сессии.","Feltarc — desktop poker analysis, hand replays, range analysis and preflop practice.");
  $('#skip').textContent=tr('К демо','Skip to demo');
  $('#head').innerHTML=`<div class="wrap bar">${logo()}<nav id="nav"><a href="#studio">${tr('Платформа','Platform')}</a><a href="#case">${tr('Разбор','Hand study')}</a><a href="#local">${tr('Приватность','Privacy')}</a><a href="#road">${tr('Планы','Roadmap')}</a><a href="#faq">FAQ</a></nav><div class="right">${language()}<a class="btn small snow" href="${release}" data-action="download">${ico('download',16)}${tr('Скачать','Download')}</a><button data-action="menu" id="burger" aria-controls="nav" aria-expanded="false" aria-label="${tr('Меню','Menu')}">${ico('menu',22)}</button></div></div>`;
  $('#hero').innerHTML=`<div class="pitch">
    <div class="eyebrow">${tr('Покерная аналитика','Poker analytics')}</div>
    <h1>${tr('Ваша игра','Your game')}<br><span>${tr('в деталях','in focus')}</span><b>.</b></h1>
    <p>${tr('Разбирайте сыгранные раздачи, исследуйте диапазоны и тренируйте решения в одном приложении для Windows.','Review hands, explore ranges and drill tough spots in one desktop app for Windows.')}</p>
    <div class="actions"><a href="#studio" class="btn mint" data-start>${ico('play',18)}${tr('Открыть демо','Try the demo')}</a><a class="btn glass" href="${release}" data-action="download">${ico('win',17)}${tr('Скачать для Windows','Download for Windows')}</a></div>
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
    const inFooter=el.closest('footer'),prev=$$('.questions details').map(d=>d.open);
    const anchor=['#studio','#case','#local','#road','#faq','#download'].map(s=>[s,$(s).getBoundingClientRect().top]).filter(([,y])=>y<=105).at(-1);
    init();$$('.questions details').forEach((d,i)=>d.open=prev[i]);
    if(page===1)replayFrame();
    $(inFooter?'footer .language':'header .language').focus({preventScroll:true});
    if(anchor)window.scrollBy({top:$(anchor[0]).getBoundingClientRect().top-anchor[1],behavior:'instant'});
    return
  }
});
Object.assign(shapes,{
 lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 1 1 8 0v3M12 14v3"/>',
 plus:'<path d="M5 12h14M12 5v14"/>',check:'<path d="m4 12 5 5L20 6"/>',
 path:'<path d="M7 5h10a4 4 0 0 1 0 8H7a3 3 0 0 0 0 6h10"/><circle cx="5" cy="5" r="2"/><circle cx="19" cy="19" r="2"/>',
 undo:'<path d="M3 4v6h6M3 10a9 9 0 1 1 2 8"/>',
 pause:'<path d="M9 5v14m6-14v14" stroke-width="4"/>',
 prev:'<path d="M6 5v14m12-13-8 6 8 6Z" fill="currentColor"/>',next:'<path d="M18 5v14M6 6l8 6-8 6Z" fill="currentColor"/>',
 expand:'<path d="M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6"/>',
 info:'<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5m0-9v.5"/>'
});
function archiveArt(){
  return `<div class="stack" aria-hidden="true"><div class="mesh"></div>${[0,1,2,3,4].map(i=>`<div class="plate" style="--i:${i}">${i===4?'<img alt="" src="assets/mark.svg" loading="lazy">':''}</div>`).join('')}</div>`
}
function horizon(){
  const lines=Array.from({length:42},(_,i)=>{
    const x=i/41;
    return `<path opacity="${.06+.24*(1-x)}" d="M-30 ${364-280*x} C280 ${315+360*x} 520 ${534-204*x} 762 ${420+40*x} S1120 ${311+309*x} 1470 ${128+234*x}"/>`
  }).join('');
  return `<svg viewBox="0 0 1440 500" preserveAspectRatio="none" fill="none" class="horizon" aria-hidden="true"><g stroke="#74e4c4" stroke-width="0.85">${lines}</g></svg>`
}
function narrative(){
  const ru=lang==='ru';
  const roadmap=ru?[
    ['Сейчас','Mystery Battle Royale','Rush и Final, импорт PokerCraft, разбор сессий, реплеер, диапазоны, редактор стратегий и тренажёр. Доступна тестовая сборка для Windows.'],
    ['В планах','MTT и Cash','Полная поддержка многостоловых турниров и кэш-игр. Для каждого формата нужны свои фильтры, отчёты и показатели.'],
    ['В планах','Публичный запуск 1.0','Планируем подготовить авторизацию и лицензирование, а после запуска дать несколько месяцев бесплатного доступа. Условия подписки ещё не определены.'],
    ['Далее','ICM и турнирная математика','Следующий этап — разбор решений с учётом структуры призов, стеков соперников и давления выплат.']
  ]:[
    ['Available now','Mystery Battle Royale','Rush and Final, PokerCraft imports, session reviews, hand replay, range analysis, strategy editing and drills. A Windows test build is available.'],
    ['Planned','MTTs and cash games','Full support for multi-table tournaments and cash games, with dedicated reporting, filters and metrics for each format.'],
    ['Planned','Public launch · 1.0','Accounts and licensing are planned before launch. We aim to offer a few months of free access when 1.0 opens to the public. Subscription terms are still undecided.'],
    ['Later','ICM and tournament math','Explore decisions in the context of payout jumps, stack distributions and tournament pressure.']
  ];
  const qa=ru?[
    ['Чем демо отличается от приложения?','Здесь показан короткий маршрут по пяти инструментам на вымышленных данных. В приложении вы работаете со своим архивом, сохраняете библиотеки и можете открыть несколько окон реплеера. Компоновка и переходы на сайте адаптированы для браузера.'],
    ['Можно ли пользоваться Feltarc во время игры?','Приложение предназначено для разбора после сессии. Оно не подключается к клиенту рума, не выводит HUD и не подсказывает действия за столом.'],
    ['Какие раздачи можно импортировать?','В текущей тестовой сборке — историю Mystery Battle Royale из PokerCraft в TXT или ZIP. Для сайта ваш архив не нужен.'],
    ['Где хранятся мои данные?','Раздачи и рабочие библиотеки остаются на вашем компьютере. Для расчётов архив никуда не отправляется. Для проверки и загрузки обновлений нужен доступ к GitHub.'],
    ['Почему при скачивании указано MBR Tracker?','Feltarc — новое имя в этом прототипе. На GitHub тестовая сборка по-прежнему называется MBR Tracker Test. Поддержка MTT, Cash и расчёты ICM запланированы.'],
    ['Сколько стоит доступ?','Демо и тестовая сборка доступны бесплатно. После публичного запуска 1.0 планируется бесплатный период, затем подписка. Её стоимость пока не объявлена.']
  ]:[
    ['How does this demo compare with the desktop app?','This is a guided example using synthetic hands. In the desktop app you can import your own history, save libraries and open multiple replayer windows. The interface and the sequence here have been adapted for the web.'],
    ['Can I use Feltarc at the tables?','It’s built for post-session review. There’s no connection to your poker client, no HUD and no real-time advice.'],
    ['Which hands can I import?','The current test build imports Mystery Battle Royale hand histories exported from PokerCraft as TXT or ZIP. The web demo needs no uploads.'],
    ['Where are my hands stored?','Hands and study libraries stay on your computer. Analysis runs locally. Checking for updates and downloading new builds requires a connection to GitHub.'],
    ['Why does the download say MBR Tracker?','Feltarc is the new name proposed in this prototype. The test build on GitHub still ships as MBR Tracker Test. MTTs, cash games and ICM are on the roadmap.'],
    ['How much does it cost?','The demo and test build are free. We plan to offer an initial free period at public launch, followed by a subscription. Pricing has yet to be announced.']
  ];
  $('#story').innerHTML=`
    <section class="wrap story local" id="local">
      <div class="copy"><div class="eyebrow">${tr('Локальный анализ','Local analysis')}</div>
      <h2>${tr('Ваши раздачи<br>остаются у вас.','Your hands<br>stay yours.')}</h2>
      <p>${tr('Импортируйте историю из PokerCraft. Приложение хранит архив и выполняет расчёты на вашем компьютере. Разбирать сессии можно и без интернета.','Import your PokerCraft history and study offline. The desktop app stores your hands and runs the calculations on your computer.')}</p>
      <div class="micro">${ico('lock',16)}${tr('Без загрузки раздач в облако','No hand histories uploaded')}</div></div>
      ${archiveArt()}
    </section>
    <section class="wrap story road" id="road">
      <div class="copy"><div class="eyebrow">${tr('Развитие платформы','Product roadmap')}</div><h2>${tr('Сегодня<br>и дальше.','Now and<br>next.')}</h2></div>
      <div class="route">${roadmap.map(([label,title,desc])=>`<article><small>${label}</small><h3>${title}</h3><p>${desc}</p></article>`).join('')}</div>
    </section>
    <section class="wrap story questions" id="faq">
      <div class="copy"><div class="eyebrow">FAQ</div><h2>${tr('Вопросы<br>и ответы.','Common<br>questions.')}</h2></div>
      <div class="qa">${qa.map(([q,a])=>`<details><summary>${q}${ico('plus',22)}</summary><p>${a}</p></details>`).join('')}</div>
    </section>
    <section class="outro" id="download">${horizon()}<div class="wrap">
      <img class="endmark" src="assets/mark.svg" alt="" width="58" height="58">
      <h2>${tr('Разберите свою игру.','Study your own hands.')}</h2>
      <p>${tr('MBR Tracker · Тестовая сборка для Windows x64','MBR Tracker · Test build for Windows x64')}</p>
      <div class="actions"><a href="${release}" data-action="download" class="btn mint">${ico('win')}${tr('Скачать для Windows','Download for Windows')}</a><a href="#studio" class="btn glass">${ico('play')}${tr('К демо','Explore demo')}</a></div>
    </div></section>`;
  $('#footer').innerHTML=`<div class="wrap bar">${logo()}<span>${tr('Для анализа после сессии','For post-session analysis')}</span><a href="#faq">FAQ</a>${language()}</div>`;
}
const modal=$('#modal');
function openDialog(body){
  modal.innerHTML=`<button class="dismiss" data-action="close" aria-label="${tr('Закрыть','Close')}">${ico('close',22)}</button>${body}`;
  if(!modal.open)modal.showModal();
}
function download(){
  openDialog(`<div class="eyebrow">Windows x64 · Test.4</div>
  <h3>MBR Tracker Test</h3>
  <p>${tr('Feltarc — новое имя в этом демо. Текущая версия приложения для Mystery Battle Royale выходит под прежним названием.','Feltarc is the name of this prototype. The current Mystery Battle Royale desktop build still uses its original name.')}</p>
  <p>${tr('На странице релиза откройте Assets и выберите','Open Assets on the release page and choose')} <strong>MBRTrackerTest.exe</strong>. ${tr('Перед обновлением сохраните копию своей базы.','Back up your database before updating.')}</p>
  <a class="btn mint" href="${binary}" rel="noopener">${ico('download')}${tr('Скачать Test.4 · 216 МБ','Download Test.4 · 216 MB')}</a>
  <a class="release" href="${release}" target="_blank" rel="noopener">${tr('Открыть релиз на GitHub','View release on GitHub')}</a>`)
}
document.addEventListener('click',e=>{
  const a=e.target.closest('[data-action]')?.dataset.action;
  if(a==='download'){e.preventDefault();download()}
  if(a==='close'||(e.target===modal&&!inside(modal,e)))modal.close();
});
function inside(el,e){const r=el.getBoundingClientRect();return e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom}
function init(){chrome();narrative();render();caseView()}
let page=0;
