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
