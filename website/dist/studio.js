'use strict';
let days=30,showMatrix=false,spot=sample[0],step=0,timer=null;
const money=x=>(x<0?'−':x>0?'+':'')+'$'+Math.abs(x);
const fmt=(x,n=1)=>Number(Number(x).toFixed(7)).toLocaleString(lang==='ru'?'ru-RU':'en-US',{minimumFractionDigits:n,maximumFractionDigits:n});
const pc=x=>fmt(x)+'%';
const signed=x=>(x>0?'+':'')+fmt(x);
const keyNow=()=>handKey(...spot.hero);
const card=(i,large=false)=>`<span aria-label="${face(i)}" class="card s${i%4} ${large?'big':''}">${ranks[rank(i)]}<i>${symbols[i%4]}</i></span>`;
const hand=(ids,large=false)=>`<span class="cards">${ids.map(i=>card(i,large)).join('')}</span>`;
const levels=()=>[tr('Префлоп','Preflop'),tr('Флоп','Flop'),tr('Тёрн','Turn'),tr('Ривер','River'),tr('Вскрытие','Showdown')];
const made=()=>lang==='ru'?['Старшая карта','Пара','Две пары','Тройка','Стрит','Флеш','Фулл-хаус','Каре','Стрит-флеш']:['High card','One pair','Two pair','Three of a kind','Straight','Flush','Full house','Quads','Straight flush'];
const spots=()=>[tr('Обзор сессий','Session overview'),tr('Повтор раздачи','Hand replay'),tr('Диапазон BTN','BTN range'),tr('Защита блайнда','Blind defence'),tr('Решение на BB','Big blind drill')];
const coaches=()=>lang==='ru'?[
 'Выберите раздачу из списка или найдите стартовую руку в матрице.',
 'Проиграйте раздачу по улицам. Перенесите карты и открытый борд в Range Lab.',
 'Задайте веса рук соперника и оставьте только нужные попадания в борд.',
 'Вернитесь к префлопу. Задайте частоты для своей руки и проверьте себя в тренажёре.',
 'Выберите действие и сравните его с частотами в своей стратегии.'
]:[
 'Pick a hand to replay, or find a starting hand in the matrix.',
 'Step through the hand. Take your cards and the visible board into Range Lab.',
 'Weight the opener’s hands and filter the range by made hands and draws.',
 'Back to preflop. Set your frequencies, then practise the spot in Trainer.',
 'Choose your play and compare it with the frequencies in your strategy.'
];
const nextText=()=>[tr('Разобрать','Replay')+' '+keyNow(),tr('Открыть в Range Lab','Open in Range Lab'),tr('К стратегии BB','Review BB strategy'),tr('Тренировать','Practise')+' '+(typeof strategyKey==='string'?strategyKey:keyNow()),tr('К статистике','Back to Tracker')];
function render(){
  const prev=document.activeElement;
  const panel=[tracker,replayer,rangeView,strategyView,trainerView][page]();
  $('#studio').innerHTML=`<div class="console">
    <div class="tabs" role="group" aria-label="${tr('Инструменты','Tools')}">${modules.map((m,i)=>`<button data-tab="${i}" aria-pressed="${page===i}">${ico(glyphs[i],20)}<span>${m}</span></button>`).join('')}</div>
    <div class="workspace" id="panel">
      <div class="ptop"><div class="ptitle"><h3>${spots()[page]}</h3><button data-do="info" class="note">${ico('info',15)}${tr('Демо-данные','Sample data')}</button></div>
        ${page===0?group([7,30,90],days,'days',i=>i+tr(' дн.','d')):page===1?hand(spot.hero)+'<strong>BB vs BTN · 25 BB</strong>':''}
      </div>
      ${panel}
    </div>
    <div class="coach"><div>${ico('path',21)}<span>${coaches()[page]}</span></div><button class="btn small mint" data-do="continue">${nextText()[page]}</button></div>
  </div>`;
  if(page===0&&!showMatrix)graphEvents();
  if(page===2)rangeEvents();
  if(page===3)strategyEvents();
  if(prev&&prev.dataset.do){
    const same=$$('#studio [data-do]').find(b=>b.dataset.do===prev.dataset.do&&b.dataset.value===prev.dataset.value);
    same?.focus({preventScroll:true})
  }
}
function group(keys,value,action,label=i=>i){
  return `<div class="group">${keys.map(i=>`<button data-do="${action}" data-value="${i}" aria-pressed="${i===value}">${label(i)}</button>`).join('')}</div>`
}
function grid(action,config){
  return `<div class="matrix">${matrix.map(k=>`<button data-do="${action}" data-value="${k}" ${config(k)}>${k}</button>`).join('')}</div>`
}
function chart(data){
  let a=data.line,hi=Math.max(...a),lo=Math.min(...a),dif=hi-lo||1;
  let points=[[0,9+178*hi/dif]];
  data.days.forEach((xs,day)=>xs.forEach((v,j)=>points.push([632*(day+(j+1)/xs.length)/days,9+178*(hi-data.series[day]-v)/dif])));
  let d=points.map(([x,y])=>x.toFixed(1)+' '+y.toFixed(1)).join('L');
  return `<div class="plot">
    <div class="axis">${[hi,(hi+lo)/2,lo].map(v=>`<span>${money(Math.round(v)).replace('+','')}</span>`).join('')}</div>
    <div class="graph" tabindex="0" role="slider" aria-label="${tr('Результат по дням','Results by day')}" aria-valuenow="${days}" aria-valuemin="1" aria-valuemax="${days}">
    <svg preserveAspectRatio="none" viewBox="0 0 640 200" aria-hidden="true">
      <defs><linearGradient id="tint" x1="0%" y1="0%" x2="0%" y2="100%"><stop stop-color="#50f8bc" stop-opacity=".24"/><stop offset="1" stop-color="#38c9a1" stop-opacity="0"/></linearGradient></defs>
      ${[9,53,98,142,187].map(y=>`<path d="M0 ${y}H640" stroke="#ffffff13" stroke-dasharray="4 4"/>`).join('')}
      <path d="M${d}L632 200H0Z" fill="url(#tint)"/>
      <path class="spark" d="M${d}" fill="none" stroke="#72f3cc" vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke-width="1.85"/>
    </svg>
    <div class="tip" hidden></div><i class="end" style="top:${points.at(-1)[1]/2}%"></i>
    <div class="dates">${[1,2,3,4,5].map(i=>`<span>${i===1?tr('День ','Day ')+'1':Math.round(days*(i-1)/4)}</span>`).join('')}</div>
    </div></div>`
}
function graphEvents(){
  const g=$('.graph'),tip=$('.tip'),d=stats(days);let i=days;
  function paint(n){
    i=Math.max(1,Math.min(days,n));g.setAttribute('aria-valuenow',i);g.setAttribute('aria-valuetext',money(d.series[i]));
    tip.hidden=false;tip.style.left=Math.min(98,100*i/days)+'%';tip.classList.toggle('flip',i/days>.57);tip.innerHTML=`<span>${tr('День','Day')} ${i} · ${money(d.series[i])}</span>`
  }
  g.onpointermove=g.onpointerdown=e=>paint(Math.round((e.clientX-g.getBoundingClientRect().left)/g.clientWidth*days));
  g.onpointerleave=g.onblur=()=>tip.hidden=true;
  g.onfocus=()=>paint(i);
  g.onkeydown=e=>{if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();paint(i+(e.key==='ArrowRight'?1:-1))}}
}
function tracker(){
  const d=stats(days);
  const items=[[tr('Раздачи','Hands'),fmt(d.n,0)],[tr('Прибыль','Net profit'),money(d.profit)],['ROI',signed(d.roi)+'%'],['VPIP',pc(d.vp)],['PFR',pc(d.pfr)],['3-Bet',pc(d.three)]];
  const mx=Math.max(...Object.values(d.keys));
  const options=sample.includes(spot)?sample:[spot,...sample.slice(0,4)];
  return `<div class="metrics">${items.map(([t,v],i)=>`<div><small>${t}</small><strong class="${i===1||i===2?d.profit>=0?'up':'negative':''}">${v}</strong></div>`).join('')}</div>
    <div class="trackcols"><div class="chart block">
      <div class="blocktitle"><strong>${showMatrix?tr('Руки, шт.','Hand counts'):tr('Прибыль, $','Profit, $')}</strong>${group([0,1],+showMatrix,'matrix',i=>i?tr('Матрица','Matrix'):tr('График','Graph'))}</div>
      ${showMatrix?`<div class="mini-grid">${grid('find',k=>`style="--pct:${(d.keys[k]||0)/mx*.74}" title="${k} · ${d.keys[k]||0}" aria-label="${k} · ${d.keys[k]||0}" ${!d.keys[k]?'disabled':''}`)}</div>` :chart(d)}
    </div><div class="hands block">
      <div class="blocktitle"><strong>${tr('Раздачи для разбора','Hands to review')}</strong><small>BB vs BTN</small></div>
      <div class="handlist">${options.map((s,i)=>`<button data-do="review" data-value="${i}" class="handrow" aria-label="${tr('Повтор','Replay')} ${handKey(...s.hero)}">${hand(s.hero)}${hand(s.board)}<span class="result ${sampleResult(s)>=0?'up':'negative'}">${signed(sampleResult(s))} BB</span>${ico('replay',18)}</button>`).join('')}</div>
    </div></div>`
}
const names=['UTG','CO','BTN','SB','BB'];
function eventLabel(f){
  const dict={ante:tr('Блайнды и анте','Blinds and antes'),check:tr('чек','checks'),bet:tr('ставка','bets'),open:tr('рейз до','raises to'),call:tr('колл','calls'),fold:tr('фолд','folds'),win:tr('забирает банк','wins'),split:tr('Делёж банка','Split pot'),flop:levels()[1],turn:levels()[2],river:levels()[3]};
  return [names[f.i],dict[f.key],f.amt?fmt(f.amt,Number.isInteger(f.amt)?0:1)+' BB':''].filter(Boolean).join(' · ')
}
function replayer(){
  const states=timeline(spot),s=states[step],up=s.street===4,n=s.street?Math.min(s.street+2,5):0;
  return `<div class="replayer"><div><div class="tableZone">
    <div class="felt"></div>
    <div class="board"><b>${tr('Банк','Pot')} · ${fmt(s.pot)} BB</b><div class="community">${spot.board.map((c,i)=>i<n?card(c,true):'<span class="blank"></span>').join('')}</div></div>
    ${names.map((p,i)=>`<div class="seat p${i} ${i===s.i?'turn':''} ${s.out.includes(i)?'out':''}">
      <small>${p}${i===4?' · Hero':''}</small><strong>${fmt(s.stacks[i])} BB</strong>
      ${i===4?hand(spot.hero):i===2&&up?hand(spot.villain):''}
    </div>`).join('')}</div>
    <div class="transport"><button aria-label="${tr('Назад','Back')}" data-do="prev" ${!step?'disabled':''}>${ico('prev')}</button>
      <button class="toggle" aria-label="${timer?tr('Пауза','Pause'):tr('Старт','Play')}" data-do="play">${ico(timer?'pause':'play',22)}</button>
      <button aria-label="${tr('Вперёд','Forward')}" data-do="next" ${up?'disabled':''}>${ico('next')}</button>
      <input type="range" min="0" max="${states.length-1}" value="${step}" id="scrub" aria-label="${tr('Событие','Event')}"><small>${step+1} / ${states.length}</small>
    </div></div>
    <div class="events block">${group([0,1,2,3],Math.min(s.street,3),'street',i=>levels()[i])}
      <div class="eventlog">${states.map((f,i)=>`<button data-do="event" aria-label="${tr('Событие','Event')} ${i+1} · ${i===states.length-1&&!up?levels()[4]:eventLabel(f)}" data-value="${i}" aria-current="${step===i}" ${i>step?'class="future"':''}>${i===states.length-1&&!up?levels()[4]:eventLabel(f)}</button>`).join('')}</div>
      <div class="readout"><small>${levels()[s.street]}</small><b>${eventLabel(s)}</b>${up?`<span>Hero · ${made()[Math.floor(score(spot.hero.concat(spot.board))/BASE)]} · ${signed(sampleResult(spot))} BB</span>`:''}</div>
    </div></div>`
}
function stop(){if(timer)clearInterval(timer);timer=null}
function replayFrame(){
  if(step>=timeline(spot).length-1)stop();
  const view=$('.replayer');if(!view)return;
  // Keep the native scrubber and transport in the document during pointer capture.
  const next=document.createElement('template');next.innerHTML=replayer();
  const root=next.content;
  const before=$$('.community .card').length;
  const activeElement=document.activeElement,focus=activeElement?.dataset.do, focusValue=activeElement?.dataset.value;
  for(let sel of ['.tableZone','.events'])view.querySelector(sel).replaceWith(root.querySelector(sel));
  for(let b of $$('.transport button')){
    const update=root.querySelector('[data-do="'+b.dataset.do+'"]');
    b.disabled=update.disabled;
    if(update.getAttribute('aria-label')!==b.getAttribute('aria-label')){
      b.setAttribute('aria-label',update.getAttribute('aria-label'));b.innerHTML=update.innerHTML
    }
  }
  $('#scrub').value=step;$('.transport small').textContent=root.querySelector('.transport small').textContent;
  const active=$('.eventlog [aria-current=true]'),l=$('.eventlog');
  if(active)l.scrollTop=active.offsetTop-l.clientHeight/2+17;
  if(focus&&!activeElement.isConnected)$$('#panel [data-do]').find(b=>b.dataset.do===focus&&b.dataset.value===focusValue)?.focus({preventScroll:true});
  if(!reduced.matches)$$('.community .card').slice(before).forEach((el,i)=>el.animate([{opacity:0,transform:'translateY(-9px) rotateY(60deg)'},{opacity:1,transform:'none'}],{duration:225,delay:i*55,fill:'backwards'}))
}
function review(s){stop();spot=s;step=0;syncSpot();go(1)}
function go(to,scroll=true){
  stop();page=to;render();if(page===1)replayFrame();
  if(!reduced.matches)$('#panel').animate([{opacity:.42,transform:'translateY(7px)'},{opacity:1,transform:'none'}],{duration:280,easing:'ease-out'});if(scroll)toStudio()
}
function info(){
  openDialog(`<div class="eyebrow">Feltarc</div><h3>${tr('Как устроено демо','About this demo')}</h3>
  <p>${tr('Статистика — синтетическая выборка турниров. График показывает накопленный результат за вычетом бай-инов. Матрица — число сдач каждого класса. Для разбора открывается учебный пример с выбранной рукой.','Tournament results are synthetic. The chart tracks cumulative profit after buy-ins. The matrix counts starting hands by class. Selecting one opens an illustrative hand for that class.')}</p>
  <p>${tr('В реплеере пять игроков со стеками 25 BB и анте 0,1 BB. Расчёты эквити идут в браузере. Стратегии придуманы для демонстрации интерфейса и не являются решением солвера.','The replayer starts five players at 25 BB with a 0.1 BB ante. Equity runs in your browser. The example strategies illustrate mixed actions and are not solver outputs.')}</p>
  <p>${tr('Демо не сохраняет правки после перезагрузки.','Demo edits last until you reload the page.')}</p>`)
}
$('#studio').addEventListener('input',e=>{if(e.target.id==='scrub'){stop();step=+e.target.value;replayFrame()}});
$('#studio').addEventListener('click',e=>{
  let el=e.target.closest('button');if(!el)return;
  const {tab,do:cmd,value:v}=el.dataset;
  if(tab!=null){
    if(+tab===2&&page===1)resetRange(Math.min(5,Math.max(3,timeline(spot)[step].street+2)));
    if(+tab!==page)go(+tab);else toStudio();
    $('#studio [aria-pressed=true]')?.focus({preventScroll:true});return
  }
  switch(cmd){
    case 'info':info();return;
    case 'continue':
      if(page===0)return review(spot);
      if(page===1){resetRange(Math.max(3,Math.min(5,timeline(spot)[step].street+2)));return go(2)}
      if(page===2){syncStrategy();return go(3)}
      if(page===3){startDrill();return go(4)}
      return go(0);
    case 'days':days=+v;break;
    case 'matrix':showMatrix=!!+v;break;
    case 'find':return review(sample.find(s=>handKey(...s.hero)===v)||spotFor(v));
    case 'review':return review((sample.includes(spot)?sample:[spot,...sample])[+v]);
    case 'street':stop();step=timeline(spot).findIndex(s=>s.street===+v);return replayFrame();
    case 'next':case 'prev':case 'event':stop();step=cmd==='event'?+v:step+(cmd==='prev'?-1:1);return replayFrame();
    case 'play':
      if(timer)stop();else{if(step===timeline(spot).length-1)step=0;timer=setInterval(()=>{step++;replayFrame()},1000)}
      return replayFrame();
    default:return more(cmd,v,el)
  }
  render()
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&timer){stop();replayFrame()}});
