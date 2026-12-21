"""One archive scope for analysis and history; no writes or parsing at query time."""
import json
from itertools import combinations
from math import isfinite

RANKS = "AKQJT98765432"
HOLDINGS = frozenset([x+x for x in RANKS] + [a+b+s for a,b in combinations(RANKS,2) for s in "so"])
POSITION = frozenset(("UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"))
PREFLOP = dict(limp="Limp", open="RFI", call_open="Call vs open", threebet="3bet",
               fourbet="4bet", squeeze="Squeeze", fold_threebet="Fold vs 3bet", call_push="Call push",
               open_push="Open push", rejam="Rejam", cold_call="Cold call",
               call_direct_push="Call direct push", fold_fourbet="Fold vs 4bet")
STREETS = {"flop": 1, "turn": 2, "river": 3}
ACTIONS = ("bets", "checks", "calls", "raises", "folds")
STREET_EVENTS = {
    "cbet": ["Flop cbet", "Turn cbet", "River cbet"],
    "fold_cbet": ["Fold vs flop cbet", "Fold vs Turn cbet", "Fold vs River cbet"],
    "check_raise": ["Flop check-raise", "Turn check-raise", "River check-raise"],
    "missed_cbet": ["Missed Flop cbet", None, None],
    "delayed_cbet": [None, "Delayed Turn cbet", None],
    "turn_probe": [None, "Turn probe", None],
}
NUMERIC = {"net_min": "h.net", "net_max": "h.net",
           "delta_min": "(h.net-h.ev)", "delta_max": "(h.net-h.ev)"}
FROM_ACTIONS = "json_each(h.actions)"


def act(alias, n):
    return f"json_extract({alias}.value,'$[{n}]')"


def marker(stat_names, args):
    args.extend(stat_names)
    return ("EXISTS (SELECT 1 FROM stats z WHERE z.hand_id=h.id AND z.name='Hero' "
            "AND z.hits>0 AND z.stat IN (" + ",".join("?" for _ in stat_names) + "))")


def dealt_cards_known():
    # Keep one definition for exact-card and class predicates. Cards revealed
    # only at showdown are not a known *starting hand* for this query.
    a,b = "json_extract(p.cards,'$[0]')", "json_extract(p.cards,'$[1]')"
    prefix = "char(10)||'Dealt to Hero ['"
    start = f"instr(h.raw,{prefix})"
    tail = f"substr(h.raw,{start}+length({prefix}),48)"
    explicit = (f"({start}>0 AND substr(replace(replace({tail},' ',''),char(9),''),1,5)"
                f"={a}||{b}||']')")
    standard = f"instr(h.raw,{prefix}||{a}||' '||{b}||']')>0"
    return f"(json_array_length(p.cards)=2 AND ({standard} OR {explicit}))"


def holding_code():
    a,b = "json_extract(p.cards,'$[0]')", "json_extract(p.cards,'$[1]')"
    ra,rb = f"substr({a},1,1)",f"substr({b},1,1)"
    sa,sb = f"substr({a},2,1)",f"substr({b},2,1)"
    ordered = f"CASE WHEN instr('{RANKS}',{ra})<instr('{RANKS}',{rb}) THEN {ra}||{rb} ELSE {rb}||{ra} END"
    return f"(CASE WHEN {ra}={rb} THEN {ra}||{rb} ELSE ({ordered})||CASE WHEN {sa}={sb} THEN 's' ELSE 'o' END END)"


def known_holding(args, labels):
    args.extend(labels)
    return holding_code()+" IN ("+",".join("?" for _ in labels)+") AND "+dealt_cards_known()


def showdown_bucket():
    from popup_stats import result_case
    return f"""(SELECT {result_case("lf")}
              FROM (SELECT 1) LEFT JOIN stats lf ON lf.hand_id=h.id AND lf.name='Hero' AND lf.stat='WTSD')"""


def raises_if_action(raw, street, kind):
    """One pass over canonical actions. NULL delegates unusual data to JSON1."""
    if not isinstance(raw, str):
        return None
    try:
        actions = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(actions, list):
        return None
    raises = 0
    matched = False
    for action in actions:
        if not isinstance(action, list) or len(action) < 3 or type(action[0]) is not int:
            return None
        current = action[0]
        if current == 0:
            raises += action[2] == 'raises'
        elif (current == street if street else current > 0) and action[1] == 'Hero' and action[2] == kind:
            matched = True
    # Every pot comparison requires a non-negative count.
    return raises if matched else -1


def match(q, base_args, f, *, batch_actions=False):
    if not f:
        return q,base_args
    if not isinstance(f,dict):
        raise ValueError("Invalid research filters")
    args=list(base_args)
    parts=[]
    if "tree" in f:
        from line_filters import compile_tree
        parts.append(compile_tree(f["tree"], args))
    cards=f.get("holding")
    if cards:
        if not isinstance(cards,list) or len(cards)>169 or not all(isinstance(v,str) and v in HOLDINGS for v in cards):
            raise ValueError("Invalid starting-hand selection")
        parts.append(known_holding(args, sorted(set(cards))))
    size=f.get("table_players")
    if size not in ("",None):
        if type(size) not in (str,int) or str(size) not in tuple(map(str,range(2,10))):
            raise ValueError("Invalid table size filter")
        parts.append("(SELECT count(*) FROM players tr WHERE tr.hand_id=h.id)=?")
        args.append(int(size))
    if pre:=f.get("pre_event"):
        if pre == "push":
            # Use prefix contributions, before any uncalled chips are returned.
            payments = "'the ante','small blind','big blind','calls','bets','raises'"
            used = (f"(SELECT sum(CASE WHEN {act('pm',2)} IN ({payments}) THEN {act('pm',3)}"
                    f" WHEN {act('pm',2)}='return' THEN -{act('pm',3)} ELSE 0 END)"
                    f" FROM {FROM_ACTIONS} pm WHERE pm.key<=ap.key AND {act('pm',1)}='Hero')")
            parts.append(f"EXISTS (SELECT 1 FROM {FROM_ACTIONS} ap WHERE {act('ap',0)}=0 AND {act('ap',1)}='Hero'"
                         f" AND {act('ap',2)} IN ('calls','raises') AND {used}=p.stack)")
        elif isinstance(pre,str) and pre in PREFLOP:
            parts.append(marker([PREFLOP[pre]],args))
        else:
            raise ValueError("Invalid preflop event")
    if pot:=f.get("pots"):
        comparisons={"unraised":"=0","single":"=1","threebet":"=2","fourbet":"=3","reraised":">=2"}
        if not isinstance(pot,str) or pot not in comparisons:
            raise ValueError("Invalid pot type")
        parts.append(f"(SELECT count(*) FROM {FROM_ACTIONS} pr WHERE {act('pr',0)}=0 "
                     f"AND {act('pr',2)}='raises')"+comparisons[pot])

    street=f.get("post_street")
    if street and (not isinstance(street,str) or street not in STREETS):
        raise ValueError("Invalid postflop street")
    st=STREETS.get(street or "")
    post=f.get("post_action")
    # Any explicitly matched Hero action already proves the street was
    # reached. Avoid a second JSON pass for prior folds on those queries.
    if st and not post:
        parts.append(f"json_array_length(h.board)>={st+2} AND NOT EXISTS (SELECT 1 FROM {FROM_ACTIONS} sf "
                     f"WHERE {act('sf',0)}<{st} AND {act('sf',1)}='Hero' AND {act('sf',2)}='folds')")
    if post:
        if not isinstance(post,str) or post not in (*ACTIONS,*STREET_EVENTS):
            raise ValueError("Invalid postflop action")
        if post in STREET_EVENTS:
            options=STREET_EVENTS[post]
            valid = [name for name in ([options[st-1]] if st else options) if name]
            parts.append(marker(valid,args) if valid else "0")
        else:
            sa=act("pa",0)
            parts.append(f"EXISTS (SELECT 1 FROM {FROM_ACTIONS} pa WHERE {sa}"+(f"={st}" if st else ">0")+
                         f" AND {act('pa',1)}='Hero' AND {act('pa',2)}=?)")
            if pot and batch_actions:
                # Only the two adjacent predicates are combined. Keep the
                # original expressions (and binding order) for the NULL path.
                original = parts.pop()
                count = parts.pop()
                parts.append(f"coalesce(mbr_raises_if_action(h.actions,?,?){comparisons[pot]},"
                             f"({count} AND {original}))")
                args.extend([st, post])
            args.append(post)

    # Count distinct live opponents at street start, not the table header.
    # Position is inferred only when exactly two live players both acted on
    # that street, so an all-in runout alone never produces IP/OOP.
    live="op.hand_id=h.id AND op.name<>'Hero'"
    if st:
        live+=(f" AND NOT EXISTS (SELECT 1 FROM {FROM_ACTIONS} ofl WHERE {act('ofl',0)}<{st}"
               f" AND {act('ofl',1)}=op.name AND {act('ofl',2)}='folds')")
    op=f.get("opponent")
    relative=f.get("relative")
    if relative or (op and st):
        if relative and (relative not in ("ip","oop") or not st):
            raise ValueError("Choose a postflop street for relative position")
        if op and (not isinstance(op,str) or op not in POSITION):
            raise ValueError("Invalid opponent position")
        roster="(SELECT json_group_array(json_array(x.name,x.position,x.stack,x.paid,x.won,x.folded)) FROM players x WHERE x.hand_id=h.id)"
        parts.append("mbr_relative(h.actions,"+roster+",?,?,?)=1")
        args.extend([st,relative or "",op or ""])
    elif op:
        if not isinstance(op,str) or op not in POSITION:
            raise ValueError("Invalid opponent position")
        parts.append(f"(SELECT count(*) FROM players op WHERE {live})=1")
        parts.append(f"EXISTS (SELECT 1 FROM players op WHERE {live} AND op.position=?)")
        args.append(op)

    if outcome:=f.get("outcome"):
        if outcome not in ("won","lost","flat"):
            raise ValueError("Invalid net result filter")
        parts.append({"won":"h.net>0","lost":"h.net<0","flat":"h.net=0"}[outcome])
    showdown=f.get("showdown")
    if showdown:
        if showdown not in ("yes","no"):
            raise ValueError("Invalid showdown filter")
        parts.append(showdown_bucket()+"='"+("showdown" if showdown=="yes" else "non_showdown")+"'")
    for key,column in NUMERIC.items():
        v=f.get(key)
        if v not in (None,""):
            try:
                number=float(v)
            except (TypeError,ValueError):
                raise ValueError("Invalid numeric result filter") from None
            if not isfinite(number):
                raise ValueError("Invalid numeric result filter")
            if key.startswith("delta_"):
                parts.append("h.ev_status IN ('adjusted','river','actual')")
            parts.append(column+(">=" if key.endswith("_min") else "<=")+"?")
            args.append(number)
    return (q+" AND "+" AND ".join("("+p+")" for p in parts) if parts else q),args
