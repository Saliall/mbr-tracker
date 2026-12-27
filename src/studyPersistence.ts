import type {Session} from "./trainerModel.ts";

type Send=(action:string,payload:object)=>Promise<unknown>;
// The native bridge rejects >1 Mi UTF-16 code units. Reserve room for its envelope.
const budget=900*1024;
export async function persistSession(send:Send,name:string,data:Session){
 const simple={name,data};
 if(JSON.stringify(simple).length<=budget)return send("study_finish",simple);
 const token=crypto.randomUUID().replace(/-/g,"");
 let batch:Session["spots"]=Object.create(null),size=0,part=0;
 const flush=async()=>{
   await send("study_stage",{token,part,spots:batch});
   part++;size=0;batch=Object.create(null);
 };
 try{
   for(const [id,spot] of Object.entries(data.spots)){
     const cost=JSON.stringify({[id]:spot}).length;
     if(cost>budget)throw Error("Training spot exceeds the transport limit");
     if(size+cost>budget)await flush();
     batch[id]=spot;size+=cost;
   }
   if(size)await flush();
   // Only the commit makes this session visible. All answers remain in one snapshot.
   const {spots:_,...rest}=data;
   return await send("study_finish",{name,token,parts:part,data:rest});
 }catch(error){
   try{await send("study_discard_stage",{token})}catch{/* Expired batches are also reclaimed. */}
   throw error;
 }
}
