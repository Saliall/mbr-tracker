"""Private, read-only differential. No tracker imports. Emits counts, no IDs/names.

Usage: python audit/data/verify_archive.py DB.sqlite3 export.zip [summaries.zip ...].
Pass the ORIGINAL archives, not data reconstructed from DB; no source files written.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import zipfile


def members(z):
    for entry in z.infolist():
        if entry.is_dir():
            continue
        suffix = Path(entry.filename).suffix.lower()
        if suffix == ".txt":
            yield z.read(entry).decode("utf-8-sig")
        elif suffix == ".zip":
            with zipfile.ZipFile(io.BytesIO(z.read(entry))) as child:
                yield from members(child)


def decimal(text):
    return Decimal(text.lstrip("$").replace(",", "."))


def chips(text):
    return int(text.replace(",", ""))


def ledger(raw):
    lines = raw.splitlines()
    head, table = lines[:2]
    ident = head.partition("#")[2].partition(":")[0]
    tournament = head.partition("Tournament #")[2].partition(",")[0]
    price = decimal(head.partition("Mystery Battle Royale ")[2].split()[0])
    level, small, big = map(chips, re.search(r"Level\s*(\d+)\(([\d,]+)/([\d,]+)", head).groups())
    played = head.rsplit(" - ", 1)[1]
    datetime.strptime(played, "%Y/%m/%d %H:%M:%S")
    seats = int(re.search(r" (\d+)-max ", table)[1])
    players, street, stakes, actions, board = {}, -1, Counter(), [], []
    for line in lines[2:]:
        if line == "*** SUMMARY ***":
            break
        if not line:
            continue
        if line.startswith("Seat "):
            seat, rest = line.split(": ", 1)
            name, stack = rest.rsplit(" (", 1)
            players[name] = [int(seat.split()[1]), chips(stack.split()[0]), 0, 0, [], 0]
            continue
        if line.startswith("*** "):
            marker = line.split("***")[1].strip()
            if marker == "HOLE CARDS":
                street = 0
            elif marker in ("FLOP", "TURN", "RIVER"):
                street = {"FLOP":1, "TURN":2, "RIVER":3}[marker]
                board = re.findall(r"[2-9TJQKA][cdhs]", line)
                stakes.clear()
            continue
        if line.startswith("Dealt to "):
            if "[" in line:
                name, rest = line[9:].split(" [", 1)
                players[name][4] = rest.rstrip("]").split()
            continue
        if line.startswith("Uncalled bet ("):
            v, name = line[14:].split(") returned to ", 1)
            value = chips(v)
            players[name][2] -= value
            stakes[name] -= value
            verb = "return"
        elif " collected " in line and line.endswith(" from pot"):
            name, val = line.rsplit(" collected ", 1)
            value = chips(val.split()[0])
            players[name][3] += value
            verb = "collect"
        else:
            name, words = line.rsplit(": ", 1)
            if words.startswith("shows ["):
                cards = words.split("[", 1)[1].split("]", 1)[0].split()
                players[name][4].extend(card for card in cards if card not in players[name][4])
                continue
            if words.startswith("posts "):
                words = words[6:]
                verb, val = words.rsplit(" ", 1)
                value = chips(val)
            else:
                tokens = words.split()
                verb = tokens[0]
                value = (chips(tokens[tokens.index("to")+1]) - stakes[name] if verb == "raises"
                         else chips(tokens[1]) if verb in ("calls", "bets") else 0)
            if verb == "folds":
                players[name][5] = 1
            if verb != "the ante":
                stakes[name] += value
            players[name][2] += value
        actions.append([street, name, verb, value])
    return ident, tournament, played, price, level, big, seats, players, actions, board


def check(db, exports):
    db.execute("BEGIN")
    diff = Counter()
    seen, amounts, stage = set(), Counter(), Counter()
    by_event, summaries = defaultdict(list), {}
    repeats = actor_count = action_count = 0
    for path in exports:
        with zipfile.ZipFile(path) as z:
            for text in members(z):
                text = text.strip()
                if text.startswith("Tournament #"):
                    lines = text.splitlines()
                    ident = lines[0].split("#")[1].split(",")[0]
                    get = lambda p: next(line.strip()[len(p):] for line in lines if line.strip().startswith(p))
                    cost = sum(map(decimal, get("Buy-in: ").split("+")))
                    prize = decimal(get("You received a total of ").rstrip("."))
                    place = int(re.match(r"\d+", get("You finished the tournament in "))[0])
                    field = int(next(l.split()[0] for l in lines if l.endswith(" Players")))
                    stamp = get("Tournament started ")
                    nominal = decimal(lines[0].split("Mystery Battle Royale ")[1].split(", Hold'em")[0])
                    val = (cost*100, prize*100, place, field, stamp, nominal)
                    if ident in summaries and summaries[ident] != val:
                        diff["source_summary_conflict"] += 1
                    summaries[ident] = val
                    continue
                for raw in re.split(r"(?m)(?=^Poker Hand #)", text):
                    raw = raw.strip()
                    if not raw:
                        continue
                    ident, t, stamp, buy, lvl, bb, size, players, actions, board = ledger(raw)
                    if ident in seen:
                        repeats += 1
                        continue
                    seen.add(ident)
                    row = db.execute("SELECT tournament,played,buyin,level,bb,table_size,raw,digest,net,actions,board,stage FROM hands WHERE id=?", (ident,)).fetchone()
                    if not row:
                        diff["missing_hand"] += 1
                        continue
                    net = players["Hero"][3]-players["Hero"][2]
                    expected = (t, stamp, buy, lvl, bb, size, raw, hashlib.sha256(raw.encode()).hexdigest(), net, actions, board)
                    actual = (row[0], row[1], Decimal(row[2]), *row[3:9], json.loads(row[9]), json.loads(row[10]))
                    for key, a, b in zip(("tournament","played","buyin","level","bb","table_size","raw","digest","net","actions","board"),expected,actual,strict=True):
                        if a != b:
                            diff[key] += 1
                    stored = {r[0]: [*r[1:5], json.loads(r[5]), r[6]] for r in db.execute(
                        "SELECT name,seat,stack,paid,won,cards,folded FROM players WHERE hand_id=?", (ident,))}
                    if stored != players:
                        diff["player_rows"] += 1
                    eff = dict(db.execute("SELECT name,effective_bb FROM players WHERE hand_id=?", (ident,)))
                    if eff != {n:min(v[1],max(w[1] for m,w in players.items() if m!=n))/bb for n,v in players.items()}:
                        diff["starting_effective_bb"] += 1
                    by_event[t].append((stamp, size, row[-1], players["Hero"][1]+net))
                    actor_count += len(players)
                    action_count += len(actions)
                    amounts[str(buy.normalize())] += 1
                    stage[row[-1]] += 1
    diff["extra_hand"] += sum(ident not in seen for ident, in db.execute("SELECT id FROM hands"))
    verified, short = 0, 0
    for t, group in by_event.items():
        group.sort()
        for stamp, size, stored, end_stack in group:
            if size == 5:
                expected = "rush"
            elif size == 9:
                expected = "final"
            else:
                # Broad external oracle, not the product's classifier: a later direct
                # Rush excludes an earlier Final; top-9 + first later 9-max, or official
                # non-Final bust, can corroborate an otherwise ambiguous table.
                short += 1
                earlier_final = any(ts <= stamp and s == 9 for ts,s,_,_ in group)
                later_rush = any(ts > stamp and s == 5 for ts,s,_,_ in group)
                later_final = any(ts > stamp and s == 9 for ts,s,_,_ in group)
                place = summaries.get(t, (0,0,None))[2]
                if not earlier_final and (later_rush or (later_final and place and place <= 9)
                        or (place and place >= 10 and any(g[3] == 0 for g in group if g[0] >= stamp))):
                    expected = "rush"
                else:
                    diff["short_not_independently_proved"] += 1
                    continue
            verified += 1
            diff["stage"] += stored != expected
    for ident,(cost,prize,place,field,stamp,buy) in summaries.items():
        record = db.execute("SELECT cost,payout,conflict FROM tournament_finance WHERE tournament=?", (ident,)).fetchone()
        if record != (cost,prize,0):
            diff["financial_row"] += 1
        finish = db.execute("SELECT evidence FROM pokercraft_finishes WHERE tournament=?", (ident,)).fetchone()
        if not finish or not finish[0] or json.loads(finish[0]) != [format(buy.normalize(),"f"),stamp,field,place]:
            diff["finish_evidence"] += 1
    diff["extra_finish"] += sum(ident not in summaries for ident, in db.execute("SELECT tournament FROM pokercraft_finishes"))
    diff["extra_finance"] += sum(ident not in summaries for ident, in db.execute("SELECT tournament FROM tournament_finance"))
    return dict(hands=len(seen), reports=len(summaries), source_repeated_ids=repeats, checked_players=actor_count,
                checked_actions=action_count, observed_stages=stage, stages_verified=verified, ambiguous_header=short,
                buyin_frequency=amounts, cost_cents=int(sum(v[0] for v in summaries.values())),
                payout_cents=int(sum(v[1] for v in summaries.values())), mismatches={k:v for k,v in diff.items() if v})


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database", type=Path)
    p.add_argument("exports", type=Path, nargs="+")
    args=p.parse_args()
    with sqlite3.connect(args.database.absolute().as_uri()+"?mode=ro", uri=True) as db:
        result=check(db,args.exports)
        print(json.dumps(result,ensure_ascii=False,sort_keys=True))
    raise SystemExit(bool(result["mismatches"]))
