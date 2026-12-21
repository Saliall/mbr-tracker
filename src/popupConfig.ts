import raw from "./popupTemplates.json";
import {STATS} from "./StatInfo";
import {continuationRegistry} from "./continuationRegistry";

export type Axis="total"|"position"|"depth"|"seats"|"opener"|"aggressor"|"pusher"|"push_depth";
export type PopupScope={position?:string;depth?:string;seats?:string;opener?:string;aggressor?:string;context_stat?:string;pusher?:string;push_depth?:string;sizing?:string;direct?:boolean;blind?:boolean;pot?:string;relative?:string;street?:string;holding?:string;result?:string};
export type CBetMode="hero"|"vs"|"missed";
type Block={kind:"rates";title:string;stats:string[]}|{kind:"results"}|{kind:"cbet";mode:CBetMode};
export type PopupTemplate={id:string;title:string;focus:string;axes:Axis[];controls:("opponent"|"sizing"|"pot"|"relative")[];note:string;baseScope:PopupScope;blocks:Block[]};
export const popupSchemaVersion=raw.schemaVersion;
const templates=raw.stages as Record<"rush"|"final",PopupTemplate[]>;
export const templatesFor=(stage:string)=>templates[stage==="final"?"final":"rush"];
const primaryByStat:Record<string,string>={
  VPIP:"opening",PFR:"opening",RFI:"opening","Open push":"opening","Cold call":"cold",
  "3bet":"three","Squeeze":"three","4bet":"responses","Call vs 3bet":"responses","Fold vs 3bet":"responses",
  "Call vs 4bet":"responses","Fold vs 4bet":"responses","Steal":"steal","Fold vs Steal":"steal","Call vs Steal":"steal","3Bet vs Steal":"steal",
  "Fold vs open":"cold","Limp":"limp","Iso":"limp","Rejam":"push","Call direct push":"push","Fold direct push":"push",
  "Call direct push · Cover":"push","Call direct push · Covered":"push","Call direct push · Equal":"push",
  "Flop cbet":"cbet","Turn cbet":"cbet","River cbet":"cbet","Flop donk":"cbet",
  "Fold vs flop cbet":"vscbet","Fold vs Turn cbet":"vscbet","Fold vs River cbet":"vscbet",
  "Missed Flop cbet":"delay","Delayed Turn cbet":"delay","Turn probe":"delay",
  "Flop check-raise":"checkraise","Turn check-raise":"checkraise","River check-raise":"checkraise","Check raise":"checkraise",
  WTSD:"showdown","WTSD postflop":"showdown","W$SD":"showdown",WWSF:"showdown",
};
export const familyOf=(key:string)=>primaryByStat[key]??"results";
export const rateKeys=(template:PopupTemplate)=>[...new Set(template.blocks.flatMap(b=>b.kind==="rates"?b.stats:[]))];
// Stat IDs are the persisted alpha.8 ledger keys, not labels. The metadata
// comes from the existing single glossary, so help does not drift by surface.
const ledgerRegistry=Object.fromEntries(Object.entries(STATS).map(([id,metadata])=>[id,{
  ...metadata,id,measure:"opportunity-rate" as const,formula:"100 × hits / opportunities",
  family:familyOf(id),
  axes:["rush","final"].flatMap(stage=>templatesFor(stage).filter(t=>rateKeys(t).includes(id)).flatMap(t=>t.axes)).filter((v,i,a)=>a.indexOf(v)===i),
}]));

// Both sources share stable IDs; derived events use the same archive scope, not stored ledger rows.
export const statisticRegistry={...ledgerRegistry,...continuationRegistry} as Record<string,{label:string;group:string;id:string;measure:string;formula:string;family:string;axes:string[]}>;
