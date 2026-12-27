'use strict';
// Card id = rank * 4 + suit. Rank zero means a deuce.
const ranks='23456789TJQKA',suits='shdc',symbols='♠♥♦♣';
const deck=Array.from({length:52},(_,i)=>i);
const cards=s=>s.split(' ').map(v=>4*ranks.indexOf(v[0])+suits.indexOf(v[1]));
const rank=id=>id>>2;
const face=id=>ranks[rank(id)]+symbols[id%4];
function handKey(a,b){
  const x=rank(a),y=rank(b);
  return ranks[Math.max(x,y)]+ranks[Math.min(x,y)]+(x===y?'':a%4===b%4?'s':'o')
}
const matrix=Array.from({length:169},(_,i)=>{
  let x=12-Math.floor(i/13),y=12-i%13;
  return ranks[Math.max(x,y)]+ranks[Math.min(x,y)]+(x===y?'':x>y?'s':'o')
});
const combos=Object.fromEntries(matrix.map(k=>[k,[]]));
for(let a of deck)for(let b=0;b<a;b++)combos[handKey(a,b)].push([a,b]);
const bit=i=>1<<i;
function straight(mask){
  for(let i=8;i>=0;i--)if((mask>>i&31)===31)return i+6;
  return (mask&4111)===4111?5:0
}
const BASE=15**5;
// Lexicographic score of the best five-card hand. The upper digit is the category.
function score(ids){
  let count=new Uint8Array(13),sc=[0,0,0,0],sm=[0,0,0,0],mask=0;
  for(let i of ids){
    let r=i>>2,s=i%4;count[r]++;sc[s]++;sm[s]|=bit(r);mask|=bit(r)
  }
  let f=sc.findIndex(n=>n>=5),sf=f<0?0:straight(sm[f]);
  if(sf)return 8*BASE+sf;
  let trips=0,pairs=[],quad=0;
  for(let r=12;r>=0;r--){
    if(count[r]===4)quad=r+2;
    if(count[r]===3&&!trips)trips=r+2;
    else if(count[r]>=2)pairs.push(r+2)
  }
  function high(bits,n,a=-1,b=-1){
    let val=0;
    for(let i=12;i>=0&&n;i--)if(i+2!==a&&i+2!==b&&(bits&bit(i))){val=val*15+i+2;n--}
    return val
  }
  if(quad)return 7*BASE+15*quad+high(mask,1,quad);
  if(trips&&pairs.length)return 6*BASE+15*trips+pairs[0];
  if(f>=0)return 5*BASE+high(sm[f],5);
  let str=straight(mask);
  if(str)return 4*BASE+str;
  if(trips)return 3*BASE+225*trips+high(mask,2,trips);
  let [a,b]=pairs;
  if(b)return 2*BASE+225*a+15*b+high(mask,1,a,b);
  if(a)return BASE+3375*a+high(mask,3,a);
  return high(mask,5)
}
function describe(pair,board){
  let ids=pair.concat(board),cat=Math.floor(score(ids)/BASE),draw=[];
  if(board.length<5){
    let m=ids.reduce((a,c)=>a|bit(rank(c)),0);
    if([0,1,2,3].some(s=>ids.filter(c=>c%4===s).length===4&&pair.some(c=>c%4===s))&&cat<5)draw.push('fd');
    if(cat<4&&deck.some(id=>!(m&bit(rank(id)))&&straight(m|bit(rank(id)))>straight(board.reduce((v,c)=>v|bit(rank(c)),0)|bit(rank(id)))))draw.push('sd')
  }
  return ['c'+cat,...draw]
}
function randomSeed(seed){
  return ()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)
}
const sample=[
 ['As Qs','Qd 8s 5s 6h Kc','Kh Qh'],
 ['Jh Th','9h 8c 2h Qs 4c','Ac Qd'],
 ['7d 7c','Ks 7s 3d 3h Tc','Ah Kd'],
 ['Ah 5h','Th 8h 2c 4d 9c','Td Jd'],
 ['Kd Js','Qh 9c 3c Td 8s','9h 9s']
].map(([h,b,v])=>({hero:cards(h),board:cards(b),villain:cards(v)}));
function spotFor(k){
  let hero=combos[k][0],pool=deck.filter(i=>!hero.includes(i)),r=randomSeed(matrix.indexOf(k)*79+17);
  let take=()=>pool.splice(Math.floor(r()*pool.length),1)[0];
  return {hero,board:Array.from({length:5},take),villain:[take(),take()]}
}
// 5-handed BB vs BTN. Each change in chips has an equal opposite entry in the pot.
function timeline(spot){
  let stacks=[25,25,25,25,25],pot=0,street=0,out=[],states=[];
  const [flop,turn,river]=[[2,0,5],[2,5,8],[3,4,9],[1.5,2,3],[2,3,7]][sample.indexOf(spot)]||[2,0,5];
  const pay=(i,v)=>{stacks[i]-=v;pot+=v};
  const save=(i,key,amt='')=>{states.push({stacks:stacks.slice(),out:out.slice(),i,key,amt,pot,street})};
  const act=(i,key,v=0)=>{pay(i,v);if(key==='fold')out.push(i);save(i,key,v||'')};
  stacks.forEach((v,i)=>pay(i,.1));pay(3,.5);pay(4,1);save(-1,'ante');
  act(0,'fold');act(1,'fold');act(2,'open',2.5);act(3,'fold');act(4,'call',1.5);
  street=1;save(-1,'flop');act(4,'check');act(2,'bet',flop);act(4,'call',flop);
  street=2;save(-1,'turn');act(4,'check');if(turn){act(2,'bet',turn);act(4,'call',turn)}else act(2,'check');
  street=3;save(-1,'river');act(4,'check');act(2,'bet',river);act(4,'call',river);
  const a=score(spot.hero.concat(spot.board)),b=score(spot.villain.concat(spot.board));
  street=4;let sum=pot;
  if(a>=b)pay(4,a===b?-sum/2:-sum);
  if(a<=b)pay(2,a===b?-sum/2:-sum);
  save(a===b?-1:a>b?4:2,a===b?'split':'win',sum);
  return states
}
function sampleResult(spot){return +(timeline(spot).at(-1).stacks[4]-25).toFixed(1)}
// A deterministic synthetic ledger, independent of the desktop archive.
function records(){
  let r=randomSeed(1955),arr=[];
  for(let d=0;d<90;d++){
    let day={d,intra:[],hands:0,profit:0,vpip:0,pfr:0,three:0,opp:0,keys:{}};
    const tournaments=23+Math.floor(r()*22);
    for(let i=0;i<tournaments;i++){
      let p=r(),fee=3;
      day.profit+=(p<.034?28:p<.095?13:p<.24?6:p<.43?3:0)-fee;
      day.intra.push(day.profit);day.hands+=11+Math.floor(r()*18)
    }
    day.buyins=tournaments*3;
    for(let i=0;i<day.hands;i++){
      let a=Math.floor(r()*52),b=Math.floor(r()*51);if(b>=a)b++;
      let k=handKey(a,b),v=r(),chance=r()<.32;
      day.keys[k]=(day.keys[k]||0)+1;
      if(v<.306)day.vpip++;
      if(v<.221)day.pfr++;
      if(chance){day.opp++;if(v<.098)day.three++}
    }
    arr.push(day)
  }
  return arr
}
const ledger=records();
function stats(days){
  let rows=ledger.slice(-days),sum=k=>rows.reduce((s,v)=>s+v[k],0),keys={},line=[0],series=[0];
  for(let row of rows){
    for(let k in row.keys)keys[k]=(keys[k]||0)+row.keys[k];
    line.push(...row.intra.map(v=>series.at(-1)+v));series.push(series.at(-1)+row.profit)
  }
  return {keys,series,line,days:rows.map(r=>r.intra),n:sum('hands'),profit:sum('profit'),roi:100*sum('profit')/sum('buyins'),vp:100*sum('vpip')/sum('hands'),pfr:100*sum('pfr')/sum('hands'),three:100*sum('three')/sum('opp')}
}
function strength(k){
  let a=ranks.indexOf(k[0]),b=ranks.indexOf(k[1]);
  return a===b?14+b*1.35:a+.74*b+(k.endsWith('s')?3.6:0)+(a-b<=2?1.1:0)
}
const idOf=pair=>pair[0]*52+pair[1];
function newWeights(){
  const weights={};
  for(let k of matrix){
    let x=strength(k);
    for(let p of combos[k])weights[idOf(p)]=x>=14||k.length===2?100:x>=12.5?65:x>=11.4?30:0
  }
  return weights
}
function distribution(hero,board,weights,filters){
  const blocked=new Set(hero.concat(board)),items=[],by={},cats={},pool=[];
  let total=0,raw=0;
  for(let k of matrix){
    const row=by[k]={possible:0,mass:0,choices:[]};
    for(let pair of combos[k]){
      if(pair.some(c=>blocked.has(c)))continue;
      let id=idOf(pair),w=weights[id]/100;
      raw+=w;row.possible++;
      if(!filters.every(f=>f.ids.has(id)))continue;
      row.choices.push(pair);
      if(!w)continue;
      const tags=describe(pair,board);
      total+=w;row.mass+=w;
      for(let tag of tags)cats[tag]=(cats[tag]||0)+w;
      items.push({id,pair,w,tags,cum:total})
    }
  }
  for(let c of deck)if(!blocked.has(c))pool.push(c);
  return {items,total,by,cats,raw,pool}
}
function equity(hero,board,dist){
  let {items,total,pool}=dist,n=0,win=0,tie=0;
  if(!total)return null;
  let rng=randomSeed(46294);
  function tally(a,b,w){win+=a>b?w:0;tie+=a===b?w:0;n+=w}
  if(board.length>=4){
    for(let c of board.length===4?pool:[-1]){
      const table=c<0?board:board.concat(c),a=score(hero.concat(table));
      for(let {pair,w} of items)if(!pair.includes(c))tally(a,score(pair.concat(table)),w)
    }
  }else{
    for(let i=0;i<16000;i++){
      let m=rng()*total,l=0,h=items.length-1;
      while(l<h){const mid=(l+h)>>1;if(items[mid].cum<=m)l=mid+1;else h=mid}
      const villain=items[l].pair,table=[...board];
      while(table.length<5){
        let card=pool[Math.floor(rng()*pool.length)];
        if(!villain.includes(card)&&!table.includes(card))table.push(card)
      }
      tally(score(hero.concat(table)),score(villain.concat(table)),1)
    }
  }
  return {pct:100*(win+tie/2)/n,tie:100*tie/n,exact:board.length>=4}
}
// Fixed-hand comparison for the editorial case study only.
// Count unordered boards once. Known hole cards of BOTH players are dead.
function knownEquity(hero,other,board){
  let win=0,tie=0,loss=0;
  let left=deck.filter(card=>![...hero,...other,...board].includes(card));
  function run(at,b){
    if(b.length<5){for(let i=at;i<left.length;i++)run(i+1,b.concat(left[i]));return}
    const diff=score(hero.concat(b))-score(other.concat(b));
    if(diff===0)tie++;else if(diff>0)win++;else loss++
  }
  run(0,board);
  const count=win+tie+loss;
  return {win,tie,loss,count,pct:100*(win+.5*tie)/count}
}
