import {handClasses} from "./RangeEditor";
type Bounds = { min?: number; max?: number };
type Step = Bounds & { who: string; action: string; unit?: string };
export type Rule = Bounds & {
  kind: string;
  v?: number;
  items?: Rule[];
  steps?: Step[];
  mode?: string;
  role?: string;
  roleStreet?: number;
  street?: number;
  value?: string;
  position?: string;
};
const fields = {
  line: "Линия улицы|Street line",
  role: "Роль соперника|Opponent role",
  heroRole: "Роль Hero|Hero role",
  position: "Позиция Hero|Hero position",
  stack: "Стек Hero, BB|Hero stack, BB",
  players: "Игроков за столом|Table size",
  participants: "В начале улицы|Live players",
  card: "Карта Hero|Hero card",
  holding: "Класс руки Hero|Hero hand class",
  raises: "Рейзов префлоп|Preflop raises",
  limped: "Лимп-банк|Limped pot",
  seen: "Hero увидел|Hero saw",
  acted: "Hero действовал|Hero acted",
  end: "Конец раздачи|Hand ended",
  exit: "Выход Hero|Hero finished",
  ip: "IP",
  oop: "OOP",
  middle: "Между игроками|In between",
  net: "Итог, фишки|Net chips",
  split: "Делёж банка|Split pot",
  allin: "Любой олл-ин|Any all-in",
  adjusted: "EV рассчитан|Adjusted EV",
  missing: "EV неполный|Incomplete EV",
  showdown: "Hero на вскрытии|Hero showdown",
};
const roles = {
  any: "Любой|Any",
  first: "Первый рейзер|First raiser",
  open: "Опенрейзер|Open raiser",
  limp: "Лимпер|Limper",
  call: "Коллер рейза|Raise caller",
  "3bet": "3-беттор|3-bettor",
  "4bet": "4-беттор|4-bettor",
  last: "Последний рейзер|Last preflop raiser",
  push: "Олл-ин|All-in",
  reply: "Колл пуша|Called shove",
  aggressor: "Агрессор улицы|Postflop aggressor",
};
const modes = {
  fragment: "Подряд|Contiguous",
  exact: "Вся улица|Exact street",
  ordered: "С пропусками|Ordered with gaps",
  hero: "Все ходы Hero|Exact Hero actions",
  villain: "Все ходы одного соперника|Exact single opponent",
};
const streets = ["Префлоп|Preflop", "Флоп|Flop", "Тёрн|Turn", "Ривер|River"];
const actions = {
  checks: "Чек|Check",
  bets: "Бет|Bet",
  calls: "Колл|Call",
  raises: "Рейз|Raise",
  folds: "Фолд|Fold",
  push: "Олл-ин|All-in",
  any: "Любое|Any",
};
const positions = [
  "UTG",
  "UTG+1",
  "MP",
  "MP+1",
  "HJ",
  "CO",
  "BTN",
  "BTN/SB",
  "SB",
  "BB",
];
const asOptions = (xs: string[]) => Object.fromEntries(xs.map((x) => [x, x]));
const step = (): Step => ({ who: "hero", action: "raises" });
function rule(kind: string): Rule {
  if (kind === "line")
    return { kind, mode: "fragment", street: 0, steps: [step()] };
  if (kind === "role" || kind === "heroRole")
    return { kind, role: "open", position: "", street: 0 };
  if (kind === "card" || kind === "position" || kind === "holding")
    return { kind, value: kind === "card" ? "As" : kind==="holding"?"AA":"BB" };
  if (["stack", "players", "raises", "net", "participants"].includes(kind))
    return { kind, min: kind === "net" ? 0 : 2, street: 1 };
  return { kind, street: 1 };
}
export const group = (): Rule => ({ v: 1, kind: "and", items: [rule("line")] });
export function LineBuilder({
  tree,
  change,
  ru,
}: {
  tree?: Rule;
  change: (value?: Rule) => void;
  ru: boolean;
}) {
  const tr = (s: string) => s.split("|")[ru ? 0 : 1] ?? s.split("|")[0];
  const select = (
    opts: Record<string, string>,
    value: string | undefined,
    set: (v: string) => void,
    title: string,
  ) => (
    <select
      aria-label={tr(title)}
      value={value ?? ""}
      onChange={(e) => set(e.target.value)}
    >
      {Object.entries(opts).map(([id, text]) => (
        <option key={id} value={id}>
          {tr(text)}
        </option>
      ))}
    </select>
  );
  const button = (text: string, click: () => void, disabled = false) => (
    <button type="button" disabled={disabled} onClick={click}>
      {tr(text)}
    </button>
  );
  const limits = (n: Bounds, set: (b: Bounds) => void, required = false) => (
    <span className="lf-bounds">
      {(["min", "max"] as const).map((key) => (
        <input
          key={key}
          type="number"
          step="any"
          required={required && n.max == null && n.min == null}
          min={key === "max" ? n.min : undefined}
          max={key === "min" ? n.max : undefined}
          placeholder={key==="min"?tr("от|min"):tr("до|max")}
          aria-label={key==="min"?tr("Минимум|Minimum"):tr("Максимум|Maximum")}
          value={n[key] ?? ""}
          onChange={(e) =>
            set({
              [key]: e.target.value === "" ? undefined : Number(e.target.value),
            })
          }
        />
      ))}
    </span>
  );
  const count = (n: Rule): number =>
    1 + (n.items ?? []).reduce((a, c) => a + count(c), 0);
  const full = !!tree && count(tree) >= 47;
  function edit(
    n: Rule,
    set: (r?: Rule) => void,
    depth: number,
  ): React.ReactNode {
    const update = (r: Partial<Rule>) => set({ ...n, ...r });
    const list = n.items,
      k = n.kind;
    const remove = button("×", () => set());
    if (list)
      return (
        <div className="lf-group">
          <div className="lf-row">
            {select(
              {
                and: "И · AND|AND",
                or: "ИЛИ · OR|OR",
                ...(list.length === 1 ? { not: "НЕ · NOT|NOT" } : {}),
              },
              k,
              (kind) => update({ kind }),
              "Логика|Logic",
            )}
            {k !== "not" && (
              <>
                {button(
                  "+ Условие|+ Condition",
                  () => update({ items: [...list, rule("role")] }),
                  full,
                )}
                {button(
                  "+ Линия|+ Line",
                  () => update({ items: [...list, rule("line")] }),
                  full,
                )}
                {depth < 4 &&
                  button(
                    "+ Группа|+ Group",
                    () => update({ items: [...list, group()] }),
                    full,
                  )}
              </>
            )}
            {remove}
          </div>
          {list.map((item, i) => (
            <div key={i}>
              {edit(
                item,
                (r) => {
                  const items = list.flatMap((old, j) =>
                    i !== j ? [old] : r ? [r] : [],
                  );
                  set(items.length ? { ...n, items } : undefined);
                },
                depth + 1,
              )}
            </div>
          ))}
        </div>
      );
    const post = ["ip", "oop", "middle"].includes(k) || n.role === "aggressor";
    const street =
      post ||
      ["participants", "seen", "acted", "exit", "end", "line"].includes(k) ||
      ["reply", "push"].includes(n.role ?? "");
    return (
      <div className="lf-rule">
        <div className="lf-row">
          {select(fields, k, (v) => set(rule(v)), "Условие|Condition")}
          {(k === "role" || k === "heroRole") &&
            select(
              roles,
              n.role,
              (role) => update({ role, street: role === "aggressor" ? 1 : 0 }),
              "Роль|Role",
            )}
          {street &&
            select(
              Object.fromEntries(
                streets.map((s, i) => [i, s]).slice(post ? 1 : 0),
              ),
              String(n.street),
              (v) => update({ street: +v }),
              "Улица|Street",
            )}
          {k === "line" &&
            select(
              modes,
              n.mode,
              (mode) => update({ mode, position:undefined, role:undefined, roleStreet:undefined, min:undefined, max:undefined }),
              "Порядок|Order",
            )}
          {k === "line" &&
            n.mode !== "hero" &&
            select(
              { "": "Любые соперники|Any opponents", ...asOptions(positions) },
              n.position,
              (position) => update({ position }),
              "Позиция соперника|Opponent position",
            )}
          {k === "line" && n.mode !== "hero" && <>
            {select({"":"Роль не задана|Unbound role",...roles}, n.role,
              (role)=>update({role:role||undefined,roleStreet:role==="aggressor"?Math.max(1,n.street??1):undefined}),
              "Связанная роль соперника|Bound opponent role")}
            {["push","reply","aggressor"].includes(n.role??"")&&select(
              Object.fromEntries(streets.map((st,i)=>[i,st]).slice(n.role==="aggressor"?1:0)),
              String(n.roleStreet??n.street??0),(v)=>update({roleStreet:+v}),"Улица роли|Role street")}
            <span>{tr("Эфф. BB соперника|Opponent eff. BB")}</span>{limits(n,update)}
          </>}
          {k === "holding" && select(asOptions(handClasses),n.value,(value)=>update({value}),"Класс руки|Hand class")}
          {k === "card" &&
            select(
              asOptions(
                [..."AKQJT98765432"].flatMap((r) =>
                  [..."shdc"].map((s) => r + s),
                ),
              ),
              n.value,
              (value) => update({ value }),
              "Карта|Card",
            )}
          {k === "position" &&
            select(
              asOptions(positions),
              n.value,
              (value) => update({ value }),
              "Позиция|Position",
            )}
          {k === "role" && (
            <>
              {select(
                { "": "Все позиции|All positions", ...asOptions(positions) },
                n.position,
                (position) => update({ position }),
                "Позиция|Position",
              )}
              <span>{tr("Эфф. BB|Eff. BB")}</span>
              {limits(n, update)}
            </>
          )}
          {["stack", "net", "players", "participants", "raises"].includes(k) &&
            limits(n, update, true)}
          {remove}
        </div>
        {n.steps?.map((s, i, steps) => {
          const patch = (p: Partial<Step>) =>
            update({
              steps: steps.map((old, j) => (i === j ? { ...s, ...p } : old)),
            });
          return (
            <div className="lf-row" key={i}>
              <b>{i + 1}</b>
              {!["hero", "villain"].includes(n.mode ?? "") &&
                select(
                  {
                    hero: "Hero",
                    villain: "Соперник|Opponent",
                    any: "Любой|Any",
                  },
                  s.who,
                  (who) => patch({ who }),
                  "Игрок|Actor",
                )}
              {select(
                actions,
                s.action,
                (action) => patch({ action }),
                "Действие|Action",
              )}
              {select(
                {
                  bb: "+ BB",
                  chips: "+ Фишки|+ Chips",
                  percent: "% банка|% pot",
                  toBB: "До BB|To BB",
                  toChips: "До фишек|To chips",
                },
                s.unit ?? "bb",
                (unit) => patch({ unit }),
                "Размер|Size",
              )}
              {limits(s, patch)}
              {button(
                "×",
                () => update({ steps: steps.filter((_, j) => i !== j) }),
                steps.length === 1,
              )}
            </div>
          );
        })}
        {n.steps &&
          button(
            "+ Действие|+ Action",
            () =>
              update({
                steps: [
                  ...n.steps!,
                  {
                    ...step(),
                    who: n.steps!.at(-1)?.who === "hero" ? "villain" : "hero",
                    action: "calls",
                  },
                ],
              }),
            n.steps.length >= 24,
          )}
      </div>
    );
  }
  return (
    <div className="lf-editor">
      {tree
        ? edit(tree, change, 0)
        : button("+ Конструктор условий и линий|+ Conditions & lines", () =>
            change(group()),
          )}
    </div>
  );
}

// Untrusted presets are data, never SQL or executable expressions.
export function validTree(tree: Rule): boolean {
  let budget = 48;
  const has = (obj: object, key: unknown) =>
    typeof key === "string" && Object.prototype.hasOwnProperty.call(obj, key);
  const validBounds = (r: Bounds) =>
    [r.min, r.max].every(
      (x) => x === undefined || (Number.isFinite(x) && Math.abs(x) < 1e15),
    ) &&
    (r.min === undefined || r.max === undefined || r.min <= r.max);
  function check(r: Rule, d: number): boolean {
    if (
      !r || typeof r!=="object" || Array.isArray(r) || (r.v!==undefined&&r.v!==1) ||
      d > 5 ||
      --budget < 0 ||
      !validBounds(r) ||
      !Object.keys(r).every((k) =>
        [
          "kind",
          "v",
          "street",
          "min",
          "max",
          "items",
          "steps",
          "position",
          "role",
          "roleStreet",
          "value",
          "mode",
        ].includes(k),
      )
    )
      return false;
    if (["and", "or", "not"].includes(r.kind))
      return (
        Object.keys(r).every(k=>["kind","v","items"].includes(k)) &&
        Array.isArray(r.items) &&
        r.items.length > 0 &&
        (r.kind !== "not" || r.items.length === 1) &&
        r.items.every((x) => check(x, d + 1))
      );
    if (
      !has(fields, r.kind) ||
      r.items !== undefined ||
      (r.street !== undefined && ![0, 1, 2, 3].includes(r.street))
    )
      return false;
    const allowed=["kind","v",...(
      ["position","card","holding"].includes(r.kind)?["value"]:
      ["stack","net","players","raises","participants"].includes(r.kind)?["street","min","max"]:
      ["role","heroRole"].includes(r.kind)?["role","street","position","min","max"]:
      r.kind==="line"?["mode","street","steps","position","role","roleStreet","min","max"]:["street"]
    )];
    if(!Object.keys(r).every(k=>allowed.includes(k)))return false;
    if (
      (r.mode !== undefined && !has(modes, r.mode)) ||
      (r.role !== undefined && !has(roles, r.role)) ||
      (r.value !== undefined && typeof r.value !== "string")
    )
      return false;
    if (
      r.position !== undefined &&
      r.position !== "" &&
      !positions.includes(r.position)
    )
      return false;
    if (r.kind === "line")
      return (
        has(modes, r.mode) &&
        Array.isArray(r.steps) &&
        r.steps.length > 0 &&
        r.steps.length <= 24 &&
        (r.roleStreet===undefined || [0,1,2,3].includes(r.roleStreet)) &&
        (r.role!=="aggressor" || (r.roleStreet??r.street??0)>0) &&
        (!(r.position||r.role||r.min!==undefined||r.max!==undefined) || r.mode==="villain" || (r.mode!=="hero"&&r.steps.some(x=>x?.who==="villain"))) &&
        r.steps.every(
          (x) =>
            x &&
            validBounds(x) &&
            has(actions, x.action) &&
            ["any", "hero", "villain"].includes(x.who) &&
            ["bb", "chips", "percent", "toBB", "toChips"].includes(
              x.unit ?? "bb",
            ) &&
            Object.keys(x).every((k) =>
              ["who", "action", "min", "max", "unit"].includes(k),
            ),
        )
      );
    if (r.steps !== undefined) return false;
    if (r.kind === "role" || r.kind === "heroRole")
      return has(roles, r.role) && (r.role !== "aggressor" || !!r.street) && (r.kind!=="heroRole" || (!r.position&&r.min===undefined&&r.max===undefined));
    if (r.kind === "position") return positions.includes(r.value ?? "");
    if (r.kind === "holding") return typeof r.value==="string"&&handClasses.includes(r.value);
    if (r.kind === "card")
      return typeof r.value === "string" && /^[2-9TJQKA][shdc]$/.test(r.value);
    return (
      !["stack", "net", "players", "participants", "raises"].includes(r.kind) ||
      r.min !== undefined ||
      r.max !== undefined
    );
  }
  return tree?.v === 1 && Array.isArray(tree.items) && check(tree, 0);
}
export function describeRule(n: Rule, ru: boolean): string {
  const tr = (v: string) => v.split("|")[ru ? 0 : 1] ?? v.split("|")[0];
  if (n.items)
    return (
      (n.kind === "not" ? "NOT " : "") +
      "(" +
      n.items
        .map((c) => describeRule(c, ru))
        .join(` ${n.kind.toUpperCase()} `) +
      ")"
    );
  const range = (v: Bounds) =>
    v.min == null && v.max == null ? "" : `${v.min ?? "…"}–${v.max ?? "…"}`;
  const line = n.steps
    ?.map((x) =>
      [
        n.mode === "hero"
          ? "Hero"
          : n.mode === "villain"
            ? tr("Соперник|Opponent")
            : x.who === "hero"
              ? "Hero"
              : x.who === "villain"
                ? tr("Соперник|Opponent")
                : tr("Любой|Any"),
        tr(actions[x.action as keyof typeof actions]),
        range(x),
        range(x) && (x.unit ?? "bb"),
      ]
        .filter(Boolean)
        .join(" "),
    )
    .join(" → ");
  return [
    tr(fields[n.kind as keyof typeof fields]),
    n.value,
    n.role && tr(roles[n.role as keyof typeof roles]),
    n.roleStreet!==undefined && tr(streets[n.roleStreet]),
    n.position,
    range(n),
    n.street != null &&
      ![
        "stack",
        "net",
        "players",
        "raises",
        "split",
        "missing",
        "adjusted",
        "limped",
        "showdown",
        "allin",
      ].includes(n.kind) &&
      tr(streets[n.street]),
    n.mode && tr(modes[n.mode as keyof typeof modes]),
    line,
  ]
    .filter(Boolean)
    .join(" ");
}
