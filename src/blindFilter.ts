/** Existing level predicates are retained, never silently approximated by BB. */
export type BlindFilter={level?:string;bb_from?:string;bb_to?:string};
export function validPostedBlindRange(x:BlindFilter){
 const valid=(v:string|undefined)=>!v||(/^[0-9]{1,9}$/.test(v)&&Number(v)>0);
 return valid(x.bb_from)&&valid(x.bb_to)&&!(x.bb_from&&x.bb_to&&Number(x.bb_from)>Number(x.bb_to));
}
export function postedChoices(sizes:number[],selected?:string){
 return [...new Set([...sizes.map(String),...(selected?[selected]:[])])].sort((a,b)=>Number(a)-Number(b));
}
