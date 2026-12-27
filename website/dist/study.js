'use strict';
let streetCase=3;
const studyData=[3,4,5].map(n=>knownEquity(sample[0].hero,sample[0].villain,sample[0].board.slice(0,n)));
function dial(pc){
  const seg=(r,angle)=>[300+r*Math.cos(angle),267+r*Math.sin(angle)];
  let spokes='',pins='';
  for(let i=0;i<151;i++){
    const t=i/150,x=(.82+t*1.36)*Math.PI;
    const wave=11*Math.sin(t*17)+9*Math.sin(t*10+.6)+18*Math.cos(t*23+1.6);
    const outer=239+(i%10===0?10:0);
    const line=(r,R)=>'M'+seg(r,x).map(c=>c.toFixed(2)).join(' ')+'L'+seg(R,x).map(c=>c.toFixed(2)).join(' ');
    const lit=t<pc/100||(pc===100);
    spokes+=`<path d="${line(200+wave*.74,outer)}" style="--a:${(i*.002).toFixed(3)}s" stroke="${lit?'url(#dialstroke)':'#384440'}" opacity="${lit?1:.63}"/>`;
    if(i%2===0)pins+=`<path d="${line(259,i%10===0?268:261)}"/>`
  }
  return `<svg viewBox="0 0 600 432" aria-hidden="true">
    <defs><linearGradient gradientUnits="userSpaceOnUse" id="dialstroke" x1="20" x2="568" y1="0" y2="0"><stop stop-color="#298970"/><stop offset=".46" stop-color="#bcffe5"/><stop offset="1" stop-color="#23c99b"/></linearGradient></defs>
    <g stroke="#889b95" opacity=".54" stroke-width="1.5">${pins}</g>
    <g stroke-width="3.1" stroke-linecap="round">${spokes}</g></svg>`
}
function caseView(){
  const ru=lang==='ru',n=streetCase,data=studyData[n-3],ex=sample[0];
  const text=ru?[
    'Топ-пара с тузом и натсовое флеш-дро. Из 990 возможных ран-аутов вы выигрываете 912, ещё 12 заканчиваются дележом.',
    'У соперника всего два аута из 44 карт. Пиковый король закроет ваш флеш. Банк у вас заберут только K♦ и K♣.',
    'На ривере выходит K♣. Соперник собирает две пары и забирает банк. Вернитесь на флоп и проверьте свою руку против всего диапазона открытия.'
  ]:[
    'Top pair, top kicker and the nut flush draw. Of the 990 possible runouts, you win 912 and chop 12.',
    'Your opponent has two outs in 44 cards. The king of spades makes your flush. Only K♦ and K♣ put your opponent ahead.',
    'The K♣ lands. Two pair wins the pot for your opponent. Go back to the flop and test your hand against the full opening range.'
  ];
  $('#case').innerHTML=`<div class="wrap caseinner">
    <div class="casecopy">
      <div class="eyebrow">${tr('Разбор раздачи','Hand study')} · BB vs BTN</div>
      <h2>${tr('Где всё<br>изменилось?','What changed<br>on the river?')}</h2>
      <div class="duel">${hand(ex.hero)}<span>vs</span>${hand(ex.villain)}<b>−${fmt(9.6)} BB</b></div>
      <p>${text[n-3]}</p>
      <div class="caseactions"><button data-case="replay">${ico('replay',19)}${tr('В реплеер','Replay street')}</button>
      <button data-case="range">${ico('grid',17)}${tr('Флоп против диапазона','Flop vs range')}</button></div>
    </div>
    <div class="casevisual">
      <div class="dial ${data.pct===0?'beat':''}">${dial(data.pct)}
        <div class="dialcenter">
          <small>${tr('Эквити против K♥ Q♥','Equity vs K♥ Q♥')}</small>
          <strong>${pc(data.pct)}</strong>
          <div class="boardcase">${ex.board.map((c,i)=>i<n?card(c,true):'<span class="blank"></span>').join('')}</div>
        </div>
      </div>
      <div class="group" role="group" aria-label="${tr('Улица','Street')}">${[3,4,5].map(x=>`<button data-case="street" data-n="${x}" aria-pressed="${n===x}">${levels()[x-2]}</button>`).join('')}</div>
      <small>${tr('Учебный пример · Точный перебор','Sample hand · Exact enumeration')}</small>
    </div>
  </div>`
}
$('#case').addEventListener('click',e=>{
  let b=e.target.closest('button');if(!b)return;
  if(b.dataset.case==='street'){
    streetCase=+b.dataset.n;caseView();
    $('#case [aria-pressed=true]').focus({preventScroll:true});return
  }
  spot=sample[0];syncSpot();
  step=timeline(spot).findIndex(s=>s.street===streetCase-2);
  if(b.dataset.case==='replay')go(1);
  else{step=6;go(2)}
});
