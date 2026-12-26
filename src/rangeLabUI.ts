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
