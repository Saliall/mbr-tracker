// Validation of known, structured facts. Unrecognised free text is not evidence:
// it still requires the existing explicit manual confirmation.
import type {Strategy} from "./strategyModel.ts";
type Query=Record<string,unknown>;
const obj=(x:unknown)=>(x&&typeof x==="object"?x:{}) as Query;
const posNames=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"];
const seat=(v:unknown)=>/^\s*[2-9]\s*$/.test(String(v))?Number(v):null;
const pos=(v:unknown)=>{const s=String(v??"").trim().toUpperCase();return posNames.includes(s)?s:""};
const bb=(v:unknown)=>{const m=String(v??"").trim().match(/^(\d+(?:[.,]\d+)?)\s*(?:bb|бб)$/i);return m?Number(m[1].replace(",",".")):null};
const bands:Record<string,[number,number]>={under10:[0,10],mid10:[10,20],mid20:[20,40],over40:[40,Infinity]};
const asNum=(v:unknown,fallback:number)=>v===undefined||v===null||v===""?fallback:Number(v);
const canon=(position:string,hu:boolean)=>hu&&["BTN/SB","BTN","SB"].includes(position)?"BTN/SB":position;
function stage(v:unknown){
 const s=String(v??"").trim().toLowerCase();
 if(["rush","раш"].includes(s))return "rush";
 if(["final","final table","финал","финальный стол","финалка"].includes(s))return "final";
 return "";
}
function ownCells(q:Query){
 const f=obj(q.stack_filter),spec=obj(f.spec);
 return {spec,cells:Array.isArray(f.cells)?f.cells.map(obj):[]};
}
export function conditions(q:Query){
 const p=obj(q.popup_scope),r=obj(q.research);
 const selects:string[][]=[];
 if(q.position)selects.push([String(q.position)]);
 if(p.position)selects.push([String(p.position)]);
 if(Array.isArray(q.chosen)&&q.chosen.length)selects.push(q.chosen.map(String));
 if(p.blind===true)selects.push(["SB","BB","BTN/SB"]);
 if(q.stat==="Steal")selects.push(["CO","BTN","SB","BTN/SB"]);
 if(["Fold vs Steal","Call vs Steal","3Bet vs Steal"].includes(String(q.stat)))selects.push(["SB","BB"]);
 const {cells}=ownCells(q);
 if(cells.length&&cells.every(c=>c.position!==undefined))selects.push(cells.map(c=>String(c.position||"unknown")));
 const allowed=selects.length?[...new Set(selects[0])].filter(s=>selects.every(g=>g.includes(s))):null;
 const seats=[seat(q.seats),seat(p.seats),seat(r.table_players),r.opponent&&!r.post_street?2:null].filter((s):s is number=>s!==null);
 const sizes=[...new Set(seats)];
 const b=[q.profile_depth,p.depth].map(d=>bands[String(d)]).filter(Boolean);
 const low=Math.max(asNum(q.min_bb,0),...b.map(a=>a[0]));
 const high=Math.min(asNum(q.max_bb,Infinity),...b.map(a=>a[1]));
 return {allowed,hero:allowed?allowed.join(" / ")||"∅":"",sizes,players:sizes.length===1?String(sizes[0]):sizes.length?"∅":"",
   stage:String(q.stage||""),low,high,unknownDepth:p.depth==="unknown"};
}
function opponentRows(v:string|undefined){
 // A comma following a BB amount/position separates seats, a decimal comma does not.
 const list=(v??"").split(/[,;\n]\s*(?=[a-zа-я])/i).map(x=>x.trim()).filter(Boolean);
 return list.map(x=>{const m=x.match(/^(\S+)(?:\s+(.+))?$/);return {p:pos(m?.[1]),n:bb(m?.[2])}});
}
function prior(v:unknown){
 const s=String(v??"").trim().toLowerCase();
 if(["unopened","folded to hero","folds to hero","неоткрытый банк","все до героя сбросили"].includes(s))return {kind:"unopened",p:"",size:null};
 // Only an entire unambiguous single opening action. Do not treat free-text bet
 // sizes or statements about future/conditional actions as the opening target.
 const m=s.match(/^(\S+)\s+(?:opens?|open[- ]raises?|опен[- ]рейз)(?:\s+(?:(?:to|до)\s+)?(\d+(?:[.,]\d+)?\s*(?:bb|бб)))?$/i);
 if(m&&pos(m[1]))return {kind:"open",p:pos(m[1]),size:bb(m[2])};
 return {kind:"unknown",p:"",size:null};
}
export function conflicts(q:Query,c:Strategy["context"]){
 const a=conditions(q),p=obj(q.popup_scope),r=obj(q.research),bad=new Set<string>();
 const num=seat(c.players),hu=num===2||a.sizes.length===1&&a.sizes[0]===2;
 const hero=pos(c.hero);
 const eq=(x:string,y:string)=>canon(x,hu)===canon(y,hu);
 if(a.allowed&&(!a.allowed.length||hero&&!a.allowed.some(x=>eq(x,hero))))bad.add("hero");
 if(stage(c.stage)&&a.stage&&stage(c.stage)!==a.stage)bad.add("stage");
 if(a.sizes.length>1||num!==null&&a.sizes.length&&!a.sizes.includes(num))bad.add("players");
 const rows=opponentRows(c.opponents);
 const size=num??(a.sizes.length===1?a.sizes[0]:null);
 const complete=size!==null&&rows.length===size-1&&rows.every(x=>!!x.p&&(!hero||!eq(x.p,hero)))&&
   new Set(rows.map(x=>canon(x.p,hu))).size===rows.length;
 const own=bb(c.stack);
 // In the trainer stack is shown on Hero's seat. Table-effective depth in the
 // tracker is min(Hero, deepest other seat), NOT necessarily Hero's own depth.
 const largest=Math.max(0,...rows.filter(x=>x.p&&(!hero||!eq(x.p,hero))).map(x=>x.n??0));
 const maxEffective=Math.min(own??Infinity,complete&&rows.every(x=>x.n!==null)?largest:Infinity);
 const minEffective=own!==null?Math.min(own,largest):0;
 if(a.low>=a.high||maxEffective<a.low||minEffective>=a.high||
   a.unknownDepth&&(q.profile_depth||q.min_bb!==undefined&&q.min_bb!==null&&q.min_bb!==""||q.max_bb!==undefined&&q.max_bb!==null&&q.max_bb!==""))bad.add("stack");
 const {cells,spec}=ownCells(q);
 if(!bad.has("hero")&&own!==null&&spec.basis==="hero"&&Array.isArray(spec.edges)&&cells.length){
   // The position and band form one tuple in SQL, not two independent IN lists.
   const band=own<=0?-1:spec.edges.filter(edge=>own>=Number(edge)).length;
   if(!cells.some(cell=>cell.band===band&&(cell.position===undefined||
       (!a.allowed||a.allowed.includes(String(cell.position||"unknown")))&&(!hero||eq(String(cell.position),hero)))))bad.add("stack");
 }
 if(a.stage&&/^(?:cash(?:\s+(?:nlhe|game))?|кэш(?:-игра)?|plo(?:4|5)?|omaha)$/i.test((c.format??"").trim()))bad.add("format");
 const knownOpp=[!r.post_street&&r.opponent,p.pusher,(p.direct===true||p.sizing)&&p.opener].map(pos).filter(Boolean);
 if(knownOpp.some(o=>hero&&eq(o,hero)||complete&&!rows.some(x=>eq(x.p,o))))bad.add("opponents");
 const prev=prior(c.previous),op=pos(p.opener),stat=String(q.stat??"");
 if(prev.kind==="open"){
   if(["RFI","Open push","Steal","Limp","Iso"].includes(stat)||op&&!eq(op,prev.p))bad.add("previous");
   if(prev.size!==null&&p.sizing&&p.sizing!==(prev.size<=2.25?"small":prev.size<=3?"medium":"large"))bad.add("sizes");
 }else if(prev.kind==="unopened"&&(["3bet","4bet","Rejam","Cold call","Squeeze","Iso","Call vs open","Fold vs open","Call vs 3bet","Fold vs 3bet","Call vs 4bet","Fold vs 4bet","Fold vs Steal","Call vs Steal","3Bet vs Steal","Call direct push","Fold direct push"].includes(stat)||p.direct===true||p.sizing||p.pusher))bad.add("previous");
 return [...bad];
}
