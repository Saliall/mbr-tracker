import {t} from "./i18n";
import {type Filters} from "./data";
import {fmt,resultTone} from "./Analytics";

type Amounts = {count:number; cost:number|null; payout:number|null; profit:number|null; roi:number|null; average:number|null};
export type FinancialReport = {known:number;total:Amounts;rows:(Amounts&{buyin:number})[];graph:[number,number][]};
export const financialScope = (filters:Filters) => ({
  financial:true, buyin:filters.buyin, date_from:filters.date_from.replace(/-/g,"/"), date_to:filters.date_to.replace(/-/g,"/"),
});
export const financeScopeLabel = "Whole tournaments · database, dates and buy-in only";
export const usd = (cents:number|null|undefined, signed=false) => cents==null?"—":fmt(cents/100,2,signed)+" $";
export const roiValue = (roi:number|null|undefined) => roi==null?"—":fmt(roi,2,true)+"%";

export function FinanceCoverage({data}:{data:FinancialReport}) {
  return <details className="finance-coverage"><summary>{t("Diagnostics")}{data.total.count<data.known&&" · "+t("Incomplete data")}</summary>{t("Confirmed financial results")}: {fmt(data.total.count)} / {fmt(data.known)} {t("tournaments")}</details>;
}
export function FinancialTable({data,error}:{data?:FinancialReport;error?:string}) {
  const values=(row:Amounts)=> <>
    <td>{fmt(row.count)}</td><td>{usd(row.cost)}</td><td>{usd(row.payout)}</td>
    <td className={resultTone(row.profit)}>{usd(row.profit,true)}</td>
    <td className={resultTone(row.roi)}>{roiValue(row.roi)}</td>
    <td className={resultTone(row.average)}>{usd(row.average,true)}</td>
  </>;
  return <section className="panel tournament-overview financial-results" aria-label={t("Financial results")}>
    <header><h2>{t("Financial results")}</h2><span className="finance-scope">{t(financeScopeLabel)}</span></header>
    {data?<><div className="finance-table-scroll"><table className="compact-grid">
      <thead><tr>{["Buy-in","Tournaments","Total cost","Payouts","Profit","ROI","Profit / tournament"].map(i=><th key={i}>{t(i)}</th>)}</tr></thead>
      <tbody>{data.rows.map(row=><tr key={row.buyin}><th scope="row">{usd(row.buyin)}</th>{values(row)}</tr>)}</tbody>
      <tfoot><tr><th scope="row">{t("Total")}</th>{values(data.total)}</tr></tfoot>
    </table></div><div className="finance-note"><FinanceCoverage data={data}/>{!data.total.count&&<span>{data.known?t("No confirmed results. Check the original Tournament Summary files for missing or conflicting costs and payouts."):t("Import original Tournament Summary files to calculate ROI.")}</span>}</div></>:
    <p role={error?"alert":"status"}>{error??t("Loading report…")}</p>}
  </section>;
}
