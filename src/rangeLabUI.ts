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

export const matrixClasses=Array.from("AKQJT98765432",(a,i)=>Array.from("AKQJT98765432",(b,j)=>i===j?a+b:i<j?a+b+"s":b+a+"o")).flat();
