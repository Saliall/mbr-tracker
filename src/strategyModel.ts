export const UNIT=100_000_000;
export type Action={id:string;name:string;color:string};
export type Mix=Record<string,number>;
export type Strategy={version:1;actions:Action[];combos:Record<string,Mix>;notes:string;context:Record<string,string>};
export type ComboModel=Record<string,string[]>;
export function units(text:string):number{
 const v=text.trim().match(/^(\d+)(?:\.(\d{1,6}))?$/);
 if(!v)throw Error("Invalid percent (up to 6 decimals)");
 const n=Number(v[1])*1_000_000+Number((v[2]??"").padEnd(6,"0"));
 if(!Number.isSafeInteger(n)||n<0||n>UNIT)throw Error("Frequency must be 0–100%");
 return n;
}
export const pct=(n:number)=>String(n/1_000_000);
export const sum=(m:Mix)=>Object.values(m).reduce((a,b)=>a+b,0);
function validateMix(s:Strategy,m:Mix){const ids=new Set(s.actions.map(a=>a.id));if(Object.entries(m).some(([k,v])=>!ids.has(k)||!Number.isSafeInteger(v)||v<0||v>UNIT)||sum(m)>UNIT)throw Error("Action frequencies exceed 100%");return Object.fromEntries(Object.entries(m).filter(([,v])=>v>0))}
function update(s:Strategy,keys:string[],rule:(m:Mix,k:string)=>Mix):Strategy{
 const combos={...s.combos};for(const k of new Set(keys)){const m=validateMix(s,rule(combos[k]??{},k));if(Object.keys(m).length)combos[k]=m;else delete combos[k]}
 return {...s,combos}
}
export const applyMix=(s:Strategy,keys:string[],m:Mix)=>update(s,keys,()=>({...m}));
export const applyAction=(s:Strategy,keys:string[],id:string,n:number,mode:"set"|"replace")=>update(s,keys,m=>mode==="replace"?{[id]:n}:{...m,[id]:n});
export const fillRest=(s:Strategy,keys:string[],id:string)=>update(s,keys,m=>({...m,[id]:(m[id]??0)+UNIT-sum(m)}));
export const clear=(s:Strategy,keys:string[])=>applyMix(s,keys,{});
export function removeAction(s:Strategy,id:string):Strategy{
 if(s.actions.length<=1)throw Error("At least one action is required");
 return update({...s,actions:s.actions.filter(a=>a.id!==id)},Object.keys(s.combos),m=>Object.fromEntries(Object.entries(m).filter(([a])=>a!==id)))
}
export function classMix(s:Strategy,keys:string[]):Mix{
 const out:Mix={};if(!keys.length)return out;
 for(const k of keys)for(const [a,n] of Object.entries(s.combos[k]??{}))out[a]=(out[a]??0)+n/keys.length;
 return out
}
export function aggregate(s:Strategy){
 const mass:Mix={};let full=0,partial=0,defined=0;
 for(const row of Object.values(s.combos)){const n=sum(row);defined+=n;if(n===UNIT)full++;else if(n>0)partial++;for(const [a,v] of Object.entries(row))mass[a]=(mass[a]??0)+v}
 return {mass,full,partial,empty:1326-full-partial,unknown:1326*UNIT-defined}
}
export function importAction(s:Strategy,id:string,weights:Record<string,number>,replaceConflicts:boolean){
 const all=[...new Set([...Object.keys(s.combos),...Object.keys(weights)])],conflicts=all.filter(k=>sum(s.combos[k]??{})-(s.combos[k]?.[id]??0)+(weights[k]??0)>UNIT);
 if(conflicts.length&&!replaceConflicts)return {strategy:s,conflicts};
 const conflictSet=new Set(conflicts);
 return {strategy:update(s,all,(m,k)=>conflictSet.has(k)?{[id]:weights[k]??0}:{...m,[id]:weights[k]??0}),conflicts};
}
