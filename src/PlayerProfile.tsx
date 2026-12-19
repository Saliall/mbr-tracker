import {t} from "./i18n";
import {frequencyHelp} from './StatInfo';
import { fmt } from './Analytics';
import type { Snapshot, Drill } from './Explorer';
import './PlayerProfile.css';

type Props = {
  data: Snapshot;
  stage: string;
  chosen: string[];
  definitions: Record<string, string>;
  select: (v: Drill) => void;
};
const order = ['UTG', 'UTG+1', 'MP', 'MP+1', 'HJ', 'CO', 'BTN', 'BTN/SB', 'SB', 'BB'];
const streets = ['Flop', 'Turn', 'River'];
const pre: [string, string][] = [
  ['RFI','RFI'],['Fold to 3Bet','Fold vs 3bet'],['Call Open Raise','Call vs open'],
  ['Fold vs open','Fold vs open'],['3Bet','3bet'],['4Bet','4bet'],['Limp','Limp'],['Squeeze','Squeeze'],
];
export function PlayerProfile({ data: d, stage, chosen, select }: Props) {
  const final = stage === 'final';
  const rows = d.positions
    .filter((r) => !chosen.length || chosen.includes(r.position))
    .sort((a, b) => order.indexOf(a.position) - order.indexOf(b.position));
  const positions = rows.map((r) => r.position);
  function value(label: string, key?: string, pos?: string, scope = pos ?? 'Total') {
    if (!key)
      return (
        <span
          className="pp-na"
          title={t("Not calculated for this breakdown")}
        >
          —
        </span>
      );
    const counts = pos === undefined ? d.stats : rows.find((r) => r.position === pos)?.counts;
    const [hits, opps] = counts?.[key] ?? [0, 0];
    const text = !opps
      ? '∅'
      : hits > 0 && 2000 * hits < opps
        ? '<0.1%'
        : fmt((100 * hits) / opps, 1) + '%';
    const title = `${t(label)} · ${t(scope)}\n${frequencyHelp(key,hits,opps)}`;
    return opps ? (
      <button
        title={title}
        onClick={() =>
          select({ stat: key, hits: hits > 0, ...(pos === undefined ? {} : { chosen: [pos] }) })
        }
      >
        {text}
      </button>
    ) : (
      <span title={title}>{text}</span>
    );
  }
  function matrix(
    title: string,
    cols: string[],
    items: [string, (string | undefined)[]][],
    byPosition = false,
  ) {
    return (
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>{t(title)}</th>
              {cols.map((c) => (
                <th key={c} data-col={c}>
                  {t(c)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {items.map(([label, keys]) => (
              <tr key={label}>
                <th>{t(label)}</th>
                {cols.map((c, i) => (
                  <td key={c}>{value(label, keys[i], byPosition && i ? c : undefined, c)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    );
  }
  const cols = ['Total', ...positions];
  const preRows=pre;
  const rates = d.rates_ready ?? (d.n > 0 && d.graph.length > 0);
  return (
    <div className="pp">
      <div className="panel pp-summary">
        <span title={t("Number of hands in the filtered sample. Events / opportunities: not applicable.")}>
          {t("Hands")} <b>{fmt(d.n)}</b>
        </span>
        <span title={t("Net big blinds per 100 hands. Events / opportunities: not applicable.")}>
          BB/100 <b>{rates ? fmt(d.summary.bb100, 2, true) : '—'}</b>
        </span>
        <span
          title={t("All-in EV per 100 hands · preliminary")}
        >
          EV BB/100 <b>{rates ? fmt(d.summary.evbb100, 2, true) : '—'}</b>
        </span>
        {['VPIP', 'PFR'].map((k) => (
          <span key={k}>
            {k} <b>{value(k, k)}</b>
          </span>
        ))}
      </div>
      {d.n > 0 && !rates && <p>{t("Incomplete net, EV or blind data · rates unavailable.")}</p>}
      {!!rates && !!d.summary.unresolved && (
        <p>
          {t("Partial or unresolved EV:")} {fmt(d.summary.unresolved)} / {fmt(d.n)}
        </p>
      )}
      {!d.n && <p>{t("No hands match the current filters.")}</p>}
      <div className="pp-grid">
        <div>
          {matrix(
            'Preflop',
            cols,
            preRows.map(([name, key]) => [name, cols.map(() => key)]),
            true,
          )}
          {matrix('Steal & Blind Defense',cols,
            ['Steal','Fold vs Steal','Call vs Steal','3Bet vs Steal'].map(k=>[k,cols.map(()=>k)]),true)}
        </div>
        <div>
          {matrix(
            'Postflop',
            ['All', ...streets],
            [
              ['Continuation Bet', [undefined, 'Flop cbet','Turn cbet','River cbet']],
              ['Fold to CBet', [undefined, 'Fold vs flop cbet','Fold vs Turn cbet','Fold vs River cbet']],
              ['Donk Bet', [undefined, 'Flop donk']],
              ['Check-Raise', ['Check raise']],
              ...(final
                ? ['bet', 'raise', 'fold facing wager'].map(
                    (s): [string, (string | undefined)[]] => [
                      s[0].toUpperCase() + s.slice(1),
                      [undefined, ...streets.map((t) => t + ' ' + s)],
                    ],
                  )
                : []),
            ],
          )}
          {matrix(
            'Showdown',
            ['Total'],
            ['WTSD', 'W$SD', 'WWSF'].map((k) => [k, [k]]),
          )}
        </div>
      </div>
      <p>
        {t("— Not available ·")} <b>∅</b> {t("No opportunities · Select a percentage to inspect hands.")}
      </p>
    </div>
  );
}
