'use strict';
let lab,dist,editing=0,strategyKey,book=0,act=0,drill;
const rr=()=>lab.board.slice(0,lab.n);
function resetRange(n=3){
  lab={hero:spot.hero.slice(),board:spot.board.slice(),n,filters:[],weights:newWeights(),key:'KQs',weight:100};
}
function syncSpot(){resetRange();syncStrategy()}
function syncStrategy(){
  book=0;strategyKey=handKey(...lab.hero);act=0;startDrill()
}
const category=k=>k==='fd'?tr('Флеш-дро','Flush draw'):k==='sd'?tr('Стрит-дро','Straight draw'):made()[+k[1]];

function selectCards(array,offset){
  return `<div class="cards">${array.map((c,i)=>`<button data-do="pick" data-value="${i+offset}" aria-label="${tr('Заменить','Change')} ${face(c)}">${card(c)}</button>`).join('')}</div>`
}
function picker(i){
  editing=i;
  const ids=lab.hero.concat(lab.board);
  openDialog(`<div class="eyebrow">${i<2?'Hero':tr('Борд','Board')} · ${card(ids[i])}</div><h3>${tr('Заменить карту','Replace card')}</h3>
  <div class="deck">${[0,1,2,3].map(s=>`<div>${[...ranks].reverse().map(r=>{
    const c=ranks.indexOf(r)*4+s;
    return `<button aria-label="${face(c)}" data-pick="${c}" ${ids.slice(0,2+lab.n).includes(c)?'disabled':''}>${card(c,true)}</button>`
  }).join('')}</div>`).join('')}</div>
  <p>${tr('При замене карты цепочка фильтров начнётся заново.','Changing a card clears the filter sequence.')}</p>`)
}
modal.addEventListener('click',e=>{
  let b=e.target.closest('[data-pick]');if(!b)return;
  let all=lab.hero.concat(lab.board),j=all.indexOf(+b.dataset.pick);
  if(j>=0)all[j]=all[editing];
  all[editing]=+b.dataset.pick;lab.hero=all.slice(0,2);lab.board=all.slice(2);lab.filters=[];
  syncStrategy();modal.close();render();$('[data-do=pick][data-value="'+editing+'"]')?.focus({preventScroll:true})
});
function rangeView(){
  dist=distribution(lab.hero,rr(),lab.weights,lab.filters);
  let eq=equity(lab.hero,rr(),dist),sel=dist.by[lab.key],h=eq?.pct||0;
  const list=Object.keys(dist.cats).sort((a,b)=>a.localeCompare(b));
  if(!sel.choices.length&&dist.items.length){lab.key=handKey(...dist.items[0].pair);sel=dist.by[lab.key];lab.weight=lab.weights[dist.items[0].id]}
  const pct=dist.total/((dist.pool.length-1)*dist.pool.length/2)*100;
  const atStreet=levels()[lab.n-2];
  return `<div class="labtop">
    <div class="field"><small>Hero</small>${selectCards(lab.hero,0)}</div>
    <div class="field"><small>${tr('Борд','Board')}</small>${selectCards(rr(),2)}</div>
    ${group([3,4,5],lab.n,'board',i=>levels()[i-2])}
    <button class="subbtn" data-do="restore">${ico('undo',15)}${tr('Сбросить','Reset')}</button>
  </div>
  <div class="labcols">
    <div class="labmain">
      <div class="labtitle"><b>${tr('Диапазон','Range')} · ${pc(pct)}</b><small>${fmt(dist.total)} ${tr('комбо','combos')}</small></div>
      ${grid('weight',k=>{
        const {possible,mass,choices}=dist.by[k],p=possible?mass/possible:0;
        return `style="--p:${(p*100).toFixed(2)}%" class="${lab.key===k?'selected ':''}${p>.59?'lit':''}" ${!choices.length?'disabled':''} title="${k} · ${fmt(mass)} / ${possible}" aria-label="${k} · ${Math.round(p*100)}%"`
      })}
      <div class="hint">${tr('Выберите ячейку, чтобы задать вес руки.','Choose a cell to set its weight.')}</div>
    </div>
    <div class="labanalysis">
      <div class="labtitle"><b>${tr('Попадание в борд','Board interaction')}</b><small>${atStreet}</small></div>
      <div class="crumbs">${lab.filters.length?lab.filters.map((f,i)=>`<button data-do="undoFilter" data-value="${i}" title="${tr('Отменить с этого шага','Undo from here')}">${levels()[f.n-2]} · ${category(f.tag)} ${ico('close',13)}</button>`).join(''):`<small>${tr('Нажмите на категорию, чтобы сузить диапазон.','Select a category to narrow the range.')}</small>`}</div>
      <div class="catlist">${list.map(k=>{
        let percent=100*dist.cats[k]/dist.total;
        return `<button data-do="filter" data-value="${k}" style="--width:${percent}%" ${percent>99.999?'disabled':''}><span>${category(k)}</span><b>${pc(percent)}</b></button>`
      }).join('')||`<small>${tr('В диапазоне нет доступных комбинаций.','No combos left in range.')}</small>`}</div>
      <div class="hint">${tr('Дро могут пересекаться с готовыми руками.','Draws can overlap with made hands.')}</div>
      ${lab.filters.length?`<button class="subbtn" data-do="unfilter">${ico('undo',15)}${tr('Снять фильтры','Clear filters')} · ${fmt(dist.raw)}</button>`:''}
    </div>
    <div class="labside">
      <div class="labtitle"><b>${tr('Эквити','Equity')}</b></div>
      <div class="eqhead"><small>Hero</small><strong>${eq?pc(h):'—'}</strong></div>
      <div class="eqbar"><div style="width:${h}%"></div></div>
      <div class="eqdet"><span>BTN</span><b>${eq?pc(100-h):'—'}</b></div>
      <div class="hint">${eq?(eq.exact?tr('Точный перебор','Exact enumeration'):tr('Монте-Карло · 16 000 прогонов','Monte Carlo · 16,000 trials')):tr('Нет выборки','No sample')}</div>
      <div class="editor"><div class="labtitle"><b>${lab.key}</b><small>${tr('Вес','Weight')} · ${fmt(sel.mass)} / ${sel.possible}</small></div>
        <div class="weightline"><input id="weight" type="range" min="0" max="100" step="5" value="${lab.weight}" aria-label="${tr('Новый вес','New weight')}"><output>${lab.weight}%</output></div>
        <button data-do="apply" class="btn small glass" ${sel.choices.length?'':'disabled'}>${tr('Задать вес','Apply weight')}</button>
        <div class="choices">${sel.choices.map(p=>`<button data-do="combo" data-value="${idOf(p)}" aria-label="${p.map(face).join(' ')} · ${lab.weights[idOf(p)]}%">${hand(p)}<small>${lab.weights[idOf(p)]}%</small></button>`).join('')}</div>
        <div class="hint">${tr('Нажмите на комбо, чтобы исключить или вернуть его.','Click any combo to remove or restore it.')}</div>
      </div>
    </div>
  </div>`
}
function rangeEvents(){
  $('#weight').oninput=e=>{lab.weight=+e.target.value;$('.weightline output').textContent=lab.weight+'%'}
}
function rangeClick(cmd,v){
  switch(cmd){
    case 'pick':return picker(+v);
    case 'restore':resetRange();syncStrategy();break;
    case 'board':
      lab.n=+v;lab.filters=lab.filters.filter(f=>f.n<=lab.n);break;
    case 'weight':{
      lab.key=v;const p=dist.by[v].choices;
      lab.weight=p.length?Math.round(p.reduce((a,c)=>a+lab.weights[idOf(c)],0)/p.length/5)*5:0;
      break}
    case 'apply':for(let p of dist.by[lab.key].choices)lab.weights[idOf(p)]=lab.weight;break;
    case 'combo':lab.weights[v]=lab.weights[v]?0:lab.weight||100;break;
    case 'filter':lab.filters.push({n:lab.n,tag:v,ids:new Set(dist.items.filter(c=>c.tags.includes(v)).map(c=>c.id))});break;
    case 'undoFilter':lab.filters=lab.filters.slice(0,+v);break;
    case 'unfilter':lab.filters=[];break;
    default:return
  }
  render();
  if(cmd==='weight'&&matchMedia('(max-width:760px)').matches)$('.editor').scrollIntoView({block:'center'})
}
function more(cmd,v){if(page===2)rangeClick(cmd,v);else if(page===3||page===4)strategyClick(cmd,v)}
const libraries=['BB vs BTN · 25 BB','BB vs CO · 25 BB','BB vs BTN · 40 BB'];
const actionNames=()=>['3-Bet',tr('Колл','Call'),tr('Фолд','Fold')];
const colors=['#ef8088','#66dbb7','#6c95df'];
function preset(k,id){
  const x=strength(k)+(id===1?-1.6:id===2?.55:0);
  if(['AA','KK','QQ','AKs'].includes(k))return [100,0,0];
  if(k==='AQs')return [[65,35,0],[50,50,0],[75,25,0]][id];
  if(k==='A5s')return [[25,75,0],[20,65,15],[35,65,0]][id];
  if(k==='JTs')return [[15,85,0],[0,100,0],[25,75,0]][id];
  if(x>=21)return [70,30,0];
  if(x>=18)return [30,70,0];
  if(x>=15||k.length===2)return [10,90,0];
  if(x>=12)return [0,80,20];
  if(x>=10)return [0,40,60];
  return [0,0,100]
}
const books=libraries.map((_,i)=>Object.fromEntries(matrix.map(k=>[k,preset(k,i)])));
function redistribute(m,a,value){
  let b=(a+1)%3,c=(a+2)%3,left=100-value,old=m[b]+m[c],out=[0,0,0];
  out[a]=value;out[b]=old?Math.round(left*m[b]/old):a===1?0:left;out[c]=left-out[b];
  return out
}
function mixStyle(m){
  return `background:linear-gradient(to right,#af525f 0 ${m[0]}%,#227961 ${m[0]}% ${100-m[2]}%,#355289 ${100-m[2]}% 100%)`
}
function frequency(m,buttons=false){
  return m.map((v,i)=>`<${buttons?'button':'div'} class="freq" style="--clr:${colors[i]}" ${buttons?`data-do="act" data-value="${i}" aria-pressed="${i===act}"`:''}><span>${actionNames()[i]}</span><b>${v}%</b></${buttons?'button':'div'}>`).join('')
}
function sampleHand(k){return handKey(...lab.hero)===k?lab.hero:combos[k][1]}
function strategyView(){
  const m=books[book][strategyKey];
  return `<div class="strategy">
    <div class="booklist"><div class="labtitle"><b>${tr('Библиотека','Library')}</b></div>
      ${libraries.map((l,i)=>`<button data-do="book" data-value="${i}" aria-pressed="${i===book}">${ico('layers',17)}${l.split(' · ').map(part=>'<span>'+part+'</span>').join(' <i>·</i> ')}</button>`).join('')}
      <p class="hint">${tr('Учебные стратегии. Изменения действуют до перезагрузки.','Example strategies. Changes last until the page reloads.')}</p>
    </div>
    <div class="mixgrid"><div class="labtitle"><b>${libraries[book]}</b><small>${tr('Префлоп','Preflop')}</small></div>
      ${grid('class',k=>`style="${mixStyle(books[book][k])}" class="${k===strategyKey?'selected':''}" title="${k} · ${books[book][k].join(' / ')}"`)}
      <div class="rangelegend">${actionNames().map((n,i)=>`<span style="--clr:${colors[i]}">${n}</span>`).join('')}</div>
    </div>
    <div class="mixedit"><div class="labtitle"><b>${strategyKey}</b>${hand(sampleHand(strategyKey))}</div>
      <div class="freqs">${frequency(m,true)}</div>
      <div class="mixbar" style="${mixStyle(m)}"></div>
      <label class="frlabel" for="freq">${tr('Частота','Frequency')} · ${actionNames()[act]}</label>
      <input id="freq" type="range" min="0" max="100" step="1" style="accent-color:${colors[act]}" value="${m[act]}">
      <div class="fractions">${[0,25,50,75,100].map(n=>`<button data-do="set" data-value="${n}">${n}%</button>`).join('')}</div>
      <p class="hint">${tr('При изменении частоты остальные веса пересчитываются до суммы 100%.','The other weights adjust to keep the total at 100%.')}</p>
      <button class="subbtn" data-do="default">${ico('undo',15)}${tr('Вернуть микс','Restore')} ${strategyKey}</button>
    </div>
  </div>`
}
function strategyEvents(){
  const el=$('#freq'),origin=books[book][strategyKey].slice();
  el.oninput=()=>{
    const mix=redistribute(origin,act,+el.value);
    books[book][strategyKey]=mix;
    $('.matrix .selected').style.cssText=$('.mixbar').style.cssText=mixStyle(mix);
    $('.matrix .selected').title=strategyKey+' · '+mix.join(' / ');
    $$('.freq b').forEach((b,i)=>b.textContent=mix[i]+'%');startDrill()
  };
  el.onchange=()=>origin.splice(0,3,...books[book][strategyKey])
}
function startDrill(){
  const next=[strategyKey,...['A5s','JTs','KJo','77','T8s','72o'].filter(k=>k!==strategyKey)].slice(0,4);
  drill={queue:next,i:0,answers:[]}
}
function trainerView(){
  const {queue,i,answers}=drill,k=queue[i],m=books[book][k],choice=answers[i],done=choice!==undefined;
  const pos=book===1?'CO':'BTN',ok=m[choice]>0;
  let combosText=m.map((v,j)=>v?actionNames()[j]+' '+v+'%':'').filter(Boolean).join(' · ');
  const count=answers.filter((value,j)=>books[book][queue[j]][value]>0).length;
  return `<div class="trainer">
    <div class="question"><div class="trainingtop"><small>${libraries[book]}</small><span>${i+1} / ${queue.length}</span></div>
    <div class="drilldots">${queue.map((q,j)=>`<i class="${j===i?'current':j<i?'seen':''}"></i>`).join('')}</div>
    <div class="hole">${hand(sampleHand(k),true)}</div>
    <h3>${tr('Ваш ход на BB','You’re in the big blind')}</h3>
    <p>${pos} ${tr('открывается до 2,5 BB. Все остальные сбросили.','opens to 2.5 BB. Everyone else folds.')}</p>
    <div class="answers">${actionNames().map((n,j)=>`<button data-do="answer" data-value="${j}" aria-pressed="${choice===j}" style="--clr:${colors[j]}" ${done?'disabled':''}>${n}</button>`).join('')}</div>
    </div>
    <div class="feedback block" aria-live="polite">${done?`
      <small>${k} · ${actionNames()[choice]} ${m[choice]}%</small>
      <h3 class="${ok?'up':'negative'}">${ok?(m[choice]===100?tr('Чистое действие','Pure action'):tr('Входит в микс','In the mix')):tr('Вне стратегии','Outside the strategy')}</h3>
      <div class="mixbar" style="${mixStyle(m)}"></div>${frequency(m)}
      <p>${ok&&m[choice]<100?tr('Это действие предусмотрено стратегией. За 100 таких ситуаций ориентир — выбрать его примерно '+m[choice]+' раз.','This play is part of the strategy. Aim to take it about '+m[choice]+' times per 100 similar spots.'):ok?tr('В этом учебном сценарии для данной руки предусмотрено только одно действие.','This example assigns the whole hand class to one action.'):tr('У выбранного действия нулевой вес. В этом сценарии предусмотрено ','The chosen action has zero weight. This strategy uses ')+combosText+'.'}</p>
      ${i+1===queue.length?`<p>${tr('Действия в стратегии','In-strategy plays')} · ${count} / ${queue.length}</p>`:''}
      <button class="btn small mint" data-do="deal">${i+1===queue.length?tr('Повторить серию','Repeat drill'):tr('Следующая рука','Next hand')}</button>`:`
      ${ico('target',48)}<h3>${tr('Проверка стратегии','Strategy check')}</h3>
      <p>${tr('Выберите действие. Любое решение с ненулевой частотой входит в стратегию, даже если вы выбираете его редко.','Pick an action. Any play with positive weight is part of the strategy, even if it’s rarely taken.')}</p>
      <small>${tr('Учебный пример из Strategy Lab','Example from Strategy Lab')}</small>`}
    </div></div>`
}
function strategyClick(cmd,v){
  switch(cmd){
    case 'book':book=+v;startDrill();break;
    case 'class':strategyKey=v;startDrill();break;
    case 'act':act=+v;break;
    case 'set':books[book][strategyKey]=redistribute(books[book][strategyKey],act,+v);startDrill();break;
    case 'default':books[book][strategyKey]=preset(strategyKey,book);startDrill();break;
    case 'answer':if(drill.answers[drill.i]!==undefined)return;drill.answers.push(+v);break;
    case 'deal':if(drill.i===drill.queue.length-1)startDrill();else drill.i++;break;
    default:return
  }
  render();
  if(matchMedia('(max-width:760px)').matches){
    if(cmd==='class')$('.mixedit').scrollIntoView({block:'center'});
    if(cmd==='answer')$('.feedback').scrollIntoView({block:'nearest'});
    if(cmd==='deal')$('.question').scrollIntoView({block:'center'})
  }
}
syncSpot();init()
