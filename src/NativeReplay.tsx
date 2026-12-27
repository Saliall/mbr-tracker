import {useEffect,useState} from "react";
import {Replay} from "./Hands";
import {call} from "./data";
import {t} from "./i18n";
import {DecisionWorkbench} from "./DecisionWorkbench";
import type {ReplaySelection,ReplayMoment} from "./replaySelection";
import "./floating-replayer.css";

export type ReplayStart={id:string;from:string;selection?:ReplaySelection;moment?:ReplayMoment;databaseId:number};
type NativeHost=Window & {mbrNativeReplay?:boolean;mbrReplayStart?:ReplayStart};
export const nativeReplayEnabled=()=>!!(window as NativeHost).mbrNativeReplay;
export const nativeReplayStart=()=>(window as NativeHost).mbrReplayStart;
export const openNativeReplay=(start:ReplayStart)=>call<void>("open_replay_window",start);

export function NativeReplay({start}:{start:ReplayStart}){
 const [hand,setHand]=useState(start);
 const [analysis,setAnalysis]=useState<{id:string;action:number}>();
 const close=()=>void call("close_replay_window").catch(()=>{});
 useEffect(()=>{document.title="Feltarc · "+t("Replayer")+" · "+hand.id},[hand.id]);
 return <main className="native-replay-shell">
  <div className="floating-replayer native-replayer" hidden={!!analysis}>
   <div className="floating-replay-content"><Replay hand={hand} moment={hand.moment} selection={hand.selection}
     backLabel={hand.from==="Player Profile"?"Statistics":hand.from} back={close}
     onNeighbor={(id,_stage,selection,moment)=>setHand({...hand,id,selection,moment})}
     onLookup={id=>setHand({...hand,id,selection:undefined,moment:undefined})}
     onAnalyze={(id,action)=>setAnalysis({id,action})}/></div>
  </div>
  {analysis&&<section className="native-replay-analysis"><button className="btn" onClick={()=>setAnalysis(undefined)}>{t("Back to replayer")}</button><DecisionWorkbench initial={analysis}/></section>}
 </main>;
}
