export type CardPickerKind="board"|"hero"|"dead";
const card=/^[2-9TJQKA][cdhs]$/;
export function exactHand(text:string):string[]{
 const m=text.trim().match(/^([2-9TJQKA][cdhs])([2-9TJQKA][cdhs])(?::(\d+(?:\.\d+)?))?$/);
 return m&&m[1]!==m[2]&&(m[3]===undefined||(+m[3]>0&&+m[3]<=100))?[m[1],m[2]]:[];
}
export function toggleCard(current:string[],c:string,blocked:string[],limit:number){
 if(current.includes(c))return current.filter(x=>x!==c);
 return card.test(c)&&!blocked.includes(c)&&current.length<limit?[...current,c]:current;
}
export function validSelection(kind:CardPickerKind,cs:string[]){
 return new Set(cs).size===cs.length&&cs.every(c=>card.test(c))&&(kind==="board"?[0,3,4,5].includes(cs.length):kind==="hero"?[0,2].includes(cs.length):cs.length<=52);
}

// Keep the exact source notation, including overrides. A drag or text session
// replaces the current entry until the next independent user action.
export type EditHistory={past:string[];text:string;future:string[]};
export function historyFor(text:string):EditHistory{return {past:[],text,future:[]}}
export function editRange(h:EditHistory,text:string,continuation=false):EditHistory{
 if(text===h.text)return h;
 return {past:continuation?h.past:[...h.past.slice(-39),h.text],text,future:[]};
}
export function stepRange(h:EditHistory,redo:boolean):EditHistory{
 const {past,text,future}=h;
 if(redo)return future.length?{past:[...past,text],text:future[0],future:future.slice(1)}:h;
 return past.length?{past:past.slice(0,-1),text:past[past.length-1],future:[text,...future]}:h;
}
export function strokeWeight(rows:{cls:string;weight:number}[],cls:string,value:number){
 const group=rows.filter(c=>c.cls===cls);
 return group.length&&group.every(c=>Math.abs(c.weight-value)<1e-10)?0:value;
}

// Present the same groups in a stable poker order regardless of source order.
const categoryOrder=[
 "straight_flush","quads","full_house","flush","straight","set","trips","board_trips",
 "two_pair","two_hole_two_pair","pocket_plus_board","board_pair_plus_hole","board_two_pair",
 "pair","overpair","top_pair","middle_pair","pocket_pair","bottom_pair","underpair","board_pair","high_card",
 "combo_draw","flush_draw","open_ended","double_gutshot","multi_rank_draw","gutshot","backdoor_flush","backdoor_straight",
 "top_kicker","other_kicker","unused_kicker","two_holes_used","one_hole_used","board_plays"
];
export function categoryRank(name:string){
 const index=categoryOrder.indexOf(name);
 return index<0?categoryOrder.length:index;
}

export function cardInput(text:string):string[]{
 const compact=text.replace(/[,\s]+/g,"");
 if(!compact)return [];
 if(!/^(?:[2-9TJQKA][cdhs])+$/i.test(compact))return [compact];
 return compact.match(/../g)!.map(c=>c[0].toUpperCase()+c[1].toLowerCase());
}
export function changeSlot(current:string[],index:number,next:string,blocked:string[]){
 if(index<0||index>current.length||!card.test(next)||blocked.includes(next)||current.includes(next))return current;
 const updated=[...current];
 updated[index]=next;
 return updated;
}

export const matrixClasses=Array.from("AKQJT98765432",(a,i)=>Array.from("AKQJT98765432",(b,j)=>i===j?a+b:i<j?a+b+"s":b+a+"o")).flat();

// If this binary weight came from a Strategy Lab unit, recover its exact decimal
// only after checking that parsing it returns the identical Range Lab number.
export function rangePercent(weight:number) {
 const u=Math.round(weight*100_000_000),percent=u/1_000_000;
 return String(percent/100===weight?percent:weight*100);
}

// Dead cards have no fixed target count: the explicit Apply completes that draft.
export function completedPick(kind:CardPickerKind,cs:string[]){
 return kind!=="dead"&&cs.length>0&&validSelection(kind,cs);
}
