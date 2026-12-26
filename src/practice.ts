import type {ReplayData} from "./HandReplayer";

// The source query already requires a legal opportunity. Locate its moment
// without using Hero's choice, the runout, payout or a reconstructed EV.
export function practiceFrame(frames:ReplayData["frames"],stat:string):number|undefined {
  const flop=stat==="Flop cbet"||stat==="Fold vs flop cbet";
  const street=flop?"flop":"preflop";
  const candidates:number[]=[];
  let raises=0, bets=0;
  let aggressor:string|null=null;
  for(let i=1;i<frames.length;i++){
    const current=frames[i], before=frames[i-1];
    if(current.street!==street)continue;
    const {kind,player}=current.event;
    if(player==="Hero"&&["folds","checks","calls","bets","raises"].includes(kind)
        &&before.street===street&&before.action_count+1===current.action_count){
      const live=Object.values(before.players).filter(p=>!p.folded);
      const matches=(
        ((stat==="RFI"||stat==="Open push")&&raises===0)||
        ((stat==="3bet"||stat==="Rejam")&&raises===1&&aggressor!=="Hero")||
        (stat==="Fold vs 3bet"&&raises===2&&aggressor!=="Hero")||
        (stat==="Call direct push"&&aggressor&&aggressor!=="Hero"&&
          live.length===2&&before.players[aggressor]?.all_in)||
        (stat==="Flop cbet"&&bets===0&&raises===0)||
        (stat==="Fold vs flop cbet"&&bets===1&&raises===0&&aggressor!=="Hero")
      );
      if(matches)candidates.push(i-1);
    }
    if(kind==="raises"){raises++;aggressor=player;}
    if(kind==="bets"){bets++;aggressor=player;}
  }
  return candidates.length===1?candidates[0]:undefined;
}

export function prefix(data:ReplayData,at:number):ReplayData {
  return {...data,raw:"",result:undefined,frames:data.frames.slice(0,at+1)};
}

export function question(stat:string, ru:boolean) {
  const prompts:Record<string,[string,string]>={
    RFI:["Открыть рейзом?","Open raise?"],
    "Open push":["Открыть пушем?","Open shove?"],
    "3bet":["Сделать 3-бет?","3-bet?"],
    Rejam:["Сделать пуш в ответ?","Rejam?"],
    "Fold vs 3bet":["Сбросить на 3-бет?","Fold to the 3-bet?"],
    "Call direct push":["Коллировать пуш?","Call the shove?"],
    "Flop cbet":["Поставить контбет?","C-bet the flop?"],
    "Fold vs flop cbet":["Сбросить на контбет?","Fold to the c-bet?"],
  };
  return prompts[stat]?.[ru?0:1];
}

// Compare the binary prompt to the immediate recorded action, never to its payoff.
export function recorded(frame:ReplayData["frames"][number],stat:string) {
  const kind=frame.event.kind;
  switch(stat){
    case "RFI":case "3bet":return kind==="raises";
    case "Open push":case "Rejam":return kind==="raises"&&frame.players.Hero.all_in;
    case "Fold vs 3bet":case "Fold vs flop cbet":return kind==="folds";
    case "Call direct push":return kind==="calls";
    case "Flop cbet":return kind==="bets";
    default:return undefined;
  }
}

export function reviewFrame(frames:ReplayData["frames"],stat:string){
 const aliases:Record<string,string>={"Steal":"RFI","Limp":"RFI","Call vs 3bet":"Fold vs 3bet",
  "Call vs open":"3bet","Fold vs open":"3bet","Cold call":"3bet","Squeeze":"3bet",
  "Call vs Steal":"3bet","Fold vs Steal":"3bet","3Bet vs Steal":"3bet","Fold direct push":"Call direct push"};
 const canonical=aliases[stat]??stat;
 if(question(canonical,false))return practiceFrame(frames,canonical);
 // For other single-street reports only use a unique Hero choice. In particular
 // never guess which of two decisions on the same street is the one wanted.
 const street=stat.match(/\b(flop|turn|river)\b/i)?.[1]?.toLowerCase();
 if(!street)return;
 const candidates=frames.flatMap((f,i)=>i>0&&f.street===street&&frames[i-1].street===street&&
   f.event.player==="Hero"&&["folds","calls","raises","checks","bets"].includes(f.event.kind)?[i-1]:[]);
 return candidates.length===1?candidates[0]:undefined;
}
