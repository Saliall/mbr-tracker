'use strict';
let lab,dist,editing=0,strategyKey,book=0,act=0,drill;
const rr=()=>lab.board.slice(0,lab.n);
function resetRange(n=3){
  lab={hero:spot.hero.slice(),board:spot.board.slice(),n,filters:[],weights:newWeights(),key:'KQs',weight:75};
}
function syncSpot(){resetRange();syncStrategy()}
function syncStrategy(){
  book=0;strategyKey=handKey(...lab.hero);act=0;startDrill()
}
const category=k=>k==='fd'?tr('Флеш-дро','Flush draw'):k==='sd'?tr('Стрит-дро','Straight draw'):made()[+k[1]];
const roleLabel=()=>tr('Ваши карты','Your cards');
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
function strategyView(){return ''}
function trainerView(){return ''}
function strategyEvents(){}
function startDrill(){}
syncSpot();init()
