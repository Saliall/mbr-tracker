import {useEffect, useRef, useState} from "react";
import {fmt} from "./Analytics";
import type {OpenReplay} from "./Explorer";
import {getLanguage, t} from "./i18n";
import {ProfileHands} from "./ProfileHands";
import type {Outcome, ProfileQuery} from "./profileInteraction";
import {STATS} from "./StatInfo";

type Props = {
  query: ProfileQuery;
  stat: string;
  counts: [number, number];
  context: string;
  openReplay: OpenReplay;
  close: () => void;
};

// Mount per selection. Keep the same scope through all three outcomes, pages
// and replayer neighbours. Counts describe opportunities, the list distinct hands.
export function OpportunityHands({query,stat,counts,context,openReplay,close}:Props) {
  const [outcome,setOutcome]=useState<Outcome>("opportunities");
  const [cache]=useState(()=>new Map<string,unknown>());
  const title=useRef<HTMLHeadingElement>(null);
  const ru=getLanguage()==="ru";
  const [hits,opps]=counts;
  const tabs: [Outcome,string][]=[
    ["opportunities",ru?"Все возможности":"All opportunities"],
    ["hits",ru?"Событие было":"Event occurred"],
    ["missed",ru?"Без события":"Event absent"],
  ];
  useEffect(()=>{
    title.current?.focus({preventScroll:true});
    title.current?.closest("section")?.scrollIntoView({block:"nearest"});
  },[]);
  return <section className="panel opportunity-hands" data-study-hands={stat}>
    <div className="analysis-toolbar">
      <h2 tabIndex={-1} ref={title}>{context} · {t(STATS[stat]?.label??stat)} · {fmt(hits)}/{fmt(opps)}</h2>
      <button className="btn ml-auto" onClick={close}>{t("Close")}</button>
    </div>
    <div className="analysis-toolbar" role="group" aria-label={t("Filter hand list")}>
      {tabs.map(([id,label])=><button key={id} type="button" className="btn" aria-pressed={outcome===id}
        onClick={()=>setOutcome(id)}>{label}</button>)}
      <small className="muted">{ru?"В списке каждая раздача показана один раз.":"Each hand is listed once."}</small>
    </div>
    <ProfileHands key={outcome} matrix={{...query,stat}} holding="" outcome={outcome} cache={cache}
      openReplay={openReplay} onShowOpportunities={()=>setOutcome("opportunities")}/>
  </section>;
}
