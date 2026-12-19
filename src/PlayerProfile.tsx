import {t} from "./i18n";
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
const pre: [string, string?][] = [
  ['RFI', 'RFI'],
  ['Fold to 3Bet', 'Fold vs 3bet'],
  ['Call Open Raise'],
  ['3Bet', '3bet'],
  ['3Bet IP'],
  ['3Bet OOP'],
  ['4Bet', '4bet'],
  ['4Bet Range'],
  ['4Bet-Fold'],
  ['Fold to 4Bet'],
  ['Call 4Bet'],
  ['5Bet'],
  ['Limp', 'Limp'],
  ['Limp-Fold'],
  ['Squeeze', 'Squeeze'],
];
export function PlayerProfile({ data: d, stage, chosen, definitions, select }: Props) {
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
          title={`${label} · ${scope}\nNot recorded for ${stage} in this breakdown.\nValue: — · Events: — · Opportunities: —`}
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
    const title = `${label} · ${scope}\n${definitions[key]}\n${opps ? text : 'No opportunities'} · Events: ${hits} · Opportunities: ${opps}`;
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
              <th>{title}</th>
              {cols.map((c) => (
                <th key={c} data-col={c}>
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {items.map(([label, keys]) => (
              <tr key={label}>
                <th>{label}</th>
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
  const preRows = pre.map(([label, key]): [string, string?] =>
    label === 'Call Open Raise' && final ? ['Call vs open', 'Call vs open'] : [label, key],
  );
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
          title={`Known-card adjusted BB per 100 hands. Events / opportunities: not applicable.\nPartial/unresolved: ${rates ? d.summary.unresolved : 'unknown'}`}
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
          {matrix(
            'Steal & Blind Defense',
            ['Total', 'BTN', 'SB', 'BB'],
            [
              'Steal',
              'Fold to 3Bet after Steal',
              '4Bet after Steal',
              'Fold vs Steal',
              'Call vs Steal',
              '3Bet vs Steal',
            ].map((k) => [k, []]),
          )}
        </div>
        <div>
          {matrix(
            'Postflop',
            ['All', ...streets],
            [
              ['Continuation Bet', [undefined, 'Flop cbet']],
              ['Fold to CBet', [undefined, 'Fold vs flop cbet']],
              ['Aggression Factor', []],
              ['Aggression Frequency', []],
              ['Donk Bet', [undefined, 'Flop donk']],
              ['Check-Raise', ['Check raise']],
              ['Missed CBet', []],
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
            'vs Flop CBet',
            ['Fold', 'Call', 'Raise'],
            [
              ['Single-raised pot', []],
              ['3Bet pot', []],
            ],
          )}
          {matrix('vs Missed CBet', streets, [
            ['Bet IP', []],
            ['Bet OOP', []],
            ['Check-Fold', []],
          ])}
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
