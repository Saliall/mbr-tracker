/** Purely presentation metadata. Never pass a display alias to the ledger. */
const synonyms:Record<string,string>={
  VPIP:"vpip vpip% vp$ip voluntarily put money in pot впип",
  PFR:"preflop raise пфр",
  RFI:"raise first in open raise openraise рфи опен рейз открытие",
  Iso:"isolation raise изолейт изоляция",
  Squeeze:"sqz сквиз",
  Steal:"ats attempt to steal стил",
  "3Bet vs Steal":"resteal рестил 3bs",
  "Fold vs Steal":"fts fold blind to steal защита блайнда",
  "Fold vs 3bet":"ф3б f3b fto3b fvs3b fold3bet",
  "Call vs 3bet":"c3b call3bet",
  "Fold vs 4bet":"f4b fto4b",
  "Call vs 4bet":"c4b",
  "Cold call":"cc coldcall колдколл холодный колл незакрывающий колд колл",
  "Call vs open":"call open raise call vs first raise",
  "Fold vs open":"fold vs first raise",
  "Open push":"openjam openshove openpush опенпуш",
  Rejam:"reshove repush rejam репуш рестил ре пуш реджем ре джем",
  "Call push":"legacy multiway мультивей",
  "Call direct push":"call shove hu heads up хедз ап",
  "Fold direct push":"fold shove hu heads up хедз ап",
  "Call direct push · Cover":"покрываю covers",
  "Call direct push · Covered":"покрывают covered",
  "Call direct push · Equal":"равные equal",
  "Flop donk":"donkbet донкбет донк бет",
  "Flop cbet":"cbf fcb flop continuation bet",
  "Turn cbet":"cbt tcb double barrel второй баррель",
  "River cbet":"cbr rcb triple barrel третий баррель",
  "Fold vs flop cbet":"fcbf ftcb fvcb fold to cbet",
  "Fold vs Turn cbet":"fcbt ftcbt",
  "Fold vs River cbet":"fcbr ftcbr",
  "Missed Flop cbet":"skip missed пропуск мисс",
  "Delayed Turn cbet":"delay delayed отложенный",
  "Turn probe":"probe проб пробник",
  WTSD:"went to showdown дошел до вскрытия втсд",
  "W$SD":"wsd wsd% won at showdown выигрыш на вскрытии",
  WWSF:"wwsf w$wsf won when saw flop выигрыш после флопа",
  Aggression:"af afq agg agg% aggression factor frequency action share фактор агрессии доля агрессивных действий",
};
const words:Record<string,string>={
  флоп:"flop",флопа:"flop",флопе:"flop",терн:"turn",терна:"turn",терне:"turn",ривер:"river",ривера:"river",ривере:"river",
  префлоп:"preflop",постфлоп:"postflop",шоудаун:"showdown",вскрытие:"showdown",
  бет:"bet",ставка:"bet",рейз:"raise",фолд:"fold",колл:"call",кол:"call",чек:"check",лимп:"limp",донк:"donk",
  пуш:"push",shove:"push",jam:"push",оллин:"push",allin:"push",стил:"steal",
  контбет:"cbet",кбет:"cbet",конбет:"cbet",сбет:"cbet",цбет:"cbet",cb:"cbet",xr:"checkraise",cr:"checkraise",чекрейз:"checkraise",
  "3б":"3bet","4б":"4bet","3b":"3bet","4b":"4bet",трибет:"3bet",форбет:"4bet",
};
function tokens(input:string) {
  return input.normalize("NFKC").toLowerCase().replace(/ё/g,"е")
    .replace(/[$%]/g,"").replace(/[-‐‑–—_/]/g," ")
    .replace(/\b([34])\s*(?:бет|bet|б|b)(?![a-zа-я])/gu,"$1bet")
    .replace(/(?:^|\s)(?:c\s*bet|continuation bet|[cскц]\s*бет|конт\s*бет)(?=\s|$)/gu," cbet")
    .replace(/\b(?:x|c) r\b|\bcheck raise\b|чек рейз/g,"checkraise")
    .replace(/\ball in\b|олл? ин/g,"push")
    .split(/[^a-zа-я0-9]+/u).filter(w=>w&&!["vs","to","на","против"].includes(w))
    .map(w=>Object.prototype.hasOwnProperty.call(words,w)?words[w]:w);
}
export function lookup(search:string,id:string,...labels:string[]) {
  const keys=tokens(search);
  if(!keys.length)return !search.trim();
  const bag=tokens([id,synonyms[id]??"",...labels].join(" "));
  return keys.every(k=>bag.some(v=>v===k||(k.length>=2&&k!=="af"&&v.startsWith(k))))||
    (keys.length===1&&keys[0].length>=4&&[id,...labels].some(label=>tokens(label).join("")===keys[0]));
}

export function exactStat(search:string,...labels:string[]) {
  const q=tokens(search);
  return !!q.length&&labels.some(label=>{
    const parts=tokens(label);
    return q.join("")===parts.join("")||
      (q.length===parts.length&&[...q].sort().join(" ")===parts.sort().join(" "));
  });
}

/** One explicit street can seed a report. A general query uses its normal default. */
export function searchStreet(text:string){
  const words=tokens(text);
  const matches=["flop","turn","river"].filter(street=>words.includes(street));
  return matches.length!==1?undefined:matches[0]==="river"?3:matches[0]==="turn"?2:1;
}
