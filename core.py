"""Native PokerCraft parser and post-session statistics. No client integration."""
from limit_key import limit_key
import io, re, zipfile, sqlite3, json, hashlib
from pathlib import Path
from datetime import datetime
from decimal import Decimal
import final_facts
import pro_stats
from dataclasses import dataclass, field
from collections import defaultdict, Counter

EXTENDED_STATS=frozenset(('Steal','Fold vs Steal','Call vs Steal','3Bet vs Steal',
                          'Fold vs open','Call vs open','Turn cbet','River cbet',
                          'Fold vs Turn cbet','Fold vs River cbet'))

HEADER = re.compile(r"Poker Hand #BR(\d+): Tournament #(\d+), Mystery Battle Royale \$([\d.,]+) Hold'em No Limit - Level\s*(\d+)\(([\d,]+)/([\d,]+)\(([\d,]+)\)\) - (\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})")
TABLE = re.compile(r"Table '([^']+)' (\d+)-max Seat #(\d+) is the button")
NUM = r'([\d,]+)'
def integer(x): return int(x.replace(',', ''))
def cards(s): return tuple(re.findall(r'(?<!\w)[2-9TJQKA][cdhs](?!\w)', s))
@dataclass
class Player:
    seat: int
    stack: int
    position: str = ''
    cards: tuple = ()
    paid: int = 0
    won: int = 0
    folded: bool = False
    allin: bool = False
    stats: dict = field(default_factory=dict)
    def mark(self, k, yes):
        n,d = self.stats.get(k,(0,0)); self.stats[k] = (n+int(yes),d+1)
@dataclass
class Hand:
    id: str
    tournament: str
    buyin: str
    level: int
    sb: int
    bb: int
    ante: int
    date: str
    table_size: int
    button: int
    raw: str
    players: dict = field(default_factory=dict)
    actions: list = field(default_factory=list)
    board: tuple = ()
    lock_board: tuple | None = None
    postflop_actors: set = field(default_factory=set)
    decisions: list = field(default_factory=list)
    snapshots: list = field(default_factory=list)
    reveals: list = field(default_factory=list)
    ante_refunds: list = field(default_factory=list)
    pot: int = 0
    rake: int = 0
    table_label: str = ''
    finish_place: int | None = None
    stage_evidence: str | None = None
    @property
    def stage(self): return self.stage_evidence or {5:'rush',9:'final'}.get(self.table_size,'unknown')
    @property
    def hero(self): return self.players['Hero']

def forced_ante_refund(street, name, amount, antes, paid, stacks, acted, folded=()):
    """A narrowly identified forced-post refund, not a live wager return."""
    opponents = [n for n in stacks if n != name]
    return (street == 0 and not acted and not folded and len(opponents)==1
            and all(paid[n] == stacks[n] == antes[n] for n in opponents)
            and paid[name] < stacks[name] and paid[name] > antes[name]
            and amount != paid[name]-antes[name]
            and amount > 0 and amount == antes[name] - max(antes[n] for n in opponents))


def exhausted_blind_seat(summary, seats, exhausted, role):
    """Use explicit summary role only when forced ante exhausted its owner.

    No positional inference or fabricated zero-chip post: a dead SB can remain
    absent. A conflicting or ambiguous summary annotation is not evidence.
    """
    names=[]
    for name,seat in seats.items():
        pattern=rf'^Seat {seat}: {re.escape(name)}((?: \((?:button|small blind|big blind)\))+)(?: |$)'
        for match in re.finditer(pattern,summary,re.M):
            if f'({role})' in match[1]: names.append(name)
    if not names: return None
    if len(names)!=1 or names[0] not in exhausted:
        raise ValueError('inconsistent absent blind summary')
    return names[0]


def validate_inferred_blinds(seats,button,size,sb,bb,inferred):
    """An assigned, unposted blind must also agree with seat geometry."""
    if not inferred: return
    def clockwise(after):
        return sorted(seats,key=lambda n:(seats[n]-after-1)%size)
    if len(seats)==2:
        expected_sb=next((n for n,seat in seats.items() if seat==button),None)
        if sb!=expected_sb or bb not in seats or bb==sb:
            raise ValueError('inconsistent heads-up blind geometry')
    elif (("small blind" in inferred and sb!=clockwise(button)[0]) or
          (bb is not None and sb is not None and bb!=clockwise(seats[sb])[0]) or
          ("big blind" in inferred and sb is None and bb!=clockwise(button)[0])):
        raise ValueError('inconsistent absent blind geometry')


def parse(raw):
    lines=raw.strip().splitlines(); m=HEADER.fullmatch(lines[0]); t=TABLE.fullmatch(lines[1]) if len(lines)>1 else None
    if not m or not t: raise ValueError('unsupported header/table')
    h=Hand('BR'+m[1],m[2],limit_key(m[3]),*[integer(m[i]) for i in range(4,8)],m[8],int(t[2]),int(t[3]),raw.strip())
    h.table_label=t[1]
    if h.bb<=0: raise ValueError('invalid blind')
    street=-1; antes=defaultdict(int); invested=defaultdict(int); price=0; last_raise=h.bb; raises=0; limpers=0; acted={}; summary=False; seen_hole=False; pot_seen=False; last_aggressor=None; preflop_aggressor=None; opener=None; cbet_seen=False; flop_bettor=None; checked=set(); sb_name=bb_name=None
    steal_events=[]; steal_open=None; continuation=None; continuation_bettor=None; continuation_seen=False
    voluntary=set(); aggression=[]; delay=False; clean_open=False; showdown_evidence=False; street_raised=False
    def check_cards():
        known = list(h.board) + [c for p in h.players.values() for c in p.cards]
        if len(set(known)) != len(known): raise ValueError('duplicate card')
    def hole(name, text):
        new = tuple(text.split())
        old = h.players[name].cards
        if len(new) not in (1,2) or cards(text)!=new or len(set(new))!=len(new) or len(set(old)|set(new))>2:
            raise ValueError('invalid or changed hole cards')
        # Folded players may expose one card; preserve already known cards.
        h.players[name].cards = tuple(dict.fromkeys(old+new))
        check_cards()
    def lock():
        h.snapshots.append((h.board,{n:(p.paid,p.folded,p.allin) for n,p in h.players.items()}))
        live=[p for p in h.players.values() if not p.folded]
        if h.lock_board is None and len(live)>1 and any(p.allin for p in live) and sum(not p.allin for p in live)<=1:
            h.lock_board=h.board
    for line in lines[2:]:
        if line=='*** SUMMARY ***': lock(); summary=True; continue
        if summary:
            # Strictly scoped to the hand's summary, not chat, nickname or board.
            if (placement:=re.fullmatch(r'Hero finished (?:the tournament )?in (\d+)(?:st|nd|rd|th) place[.!]?',line)):
                position=int(placement[1])
                if h.finish_place is not None and h.finish_place!=position:
                    raise ValueError('conflicting finish placements')
                h.finish_place=position
            if line.startswith('Total pot '):
                x=re.fullmatch(r'Total pot '+NUM+r' \| Rake '+NUM+r'(?: \| (?:Jackpot|Bingo|Fortune|Tax) 0)*',line)
                if not x: raise ValueError('unsupported fees')
                h.pot,h.rake=map(integer,x.groups()); pot_seen=True
            continue
        if not line.strip(): continue
        if (x:=re.fullmatch(r'Seat (\d+): (.+) \('+NUM+r' in chips\)',line)):
            if x[2] in h.players or any(p.seat==int(x[1]) for p in h.players.values()):
                raise ValueError('duplicate seat or player')
            h.players[x[2]]=Player(int(x[1]),integer(x[3])); continue
        if line=='*** HOLE CARDS ***':
            street=0; seen_hole=True; price=h.bb
            # A seat can have the assigned blind but no blind payment left after
            # ante. Only an explicit matching summary role establishes it.
            summary_text=raw.partition('*** SUMMARY ***')[2]
            seat_ids={n:p.seat for n,p in h.players.items()}
            exhausted={n for n,p in h.players.items() if p.stack>0 and p.paid==p.stack==antes[n]}
            inferred=set()
            if sb_name is None:
                sb_name=exhausted_blind_seat(summary_text,seat_ids,exhausted,'small blind')
                if sb_name: inferred.add('small blind')
            if bb_name is None:
                bb_name=exhausted_blind_seat(summary_text,seat_ids,exhausted,'big blind')
                if bb_name: inferred.add('big blind')
            validate_inferred_blinds(seat_ids,h.button,h.table_size,sb_name,bb_name,inferred)
            continue
        if line.startswith('*** ') and any(line.startswith('*** '+s) for s in ('FLOP','TURN','RIVER')):
            new = cards(line)
            if street not in (0,1,2) or not line.startswith(('*** FLOP ***','*** TURN ***','*** RIVER ***')[street]) or len(new)!=street+3 or new[:len(h.board)]!=h.board:
                raise ValueError('invalid board transition')
            if street==1:
                live={n for n,p in h.players.items() if not p.folded and not p.allin}
                delay=bool(len(live)==2 and not price and preflop_aggressor in live and live.issubset(checked)
                           and all(not h.players[n].allin for n in live))
            continuation=(preflop_aggressor if street==0 else
                          continuation_bettor if continuation_bettor==last_aggressor else None)
            continuation_bettor=None; continuation_seen=False; street_raised=False
            lock(); street+=1; h.board=new; check_cards(); invested.clear(); price=0; last_raise=h.bb; acted.clear(); checked.clear(); continue
        if line in ('*** SHOWDOWN ***','*** SHOW DOWN ***'): showdown_evidence=True; lock(); continue
        if (x:=re.fullmatch(r'Dealt to (.+?)(?: \[([^]]+)\])?\s*',line)):
            if x[2]: hole(x[1],x[2])
            continue
        if (x:=re.fullmatch(r'Uncalled bet \('+NUM+r'\) returned to (.+)',line)):
            p=h.players[x[2]]; amount=integer(x[1])
            # PokerCraft may return excess mandatory ante as well as a blind.
            if amount<=0 or amount>p.paid: raise ValueError('invalid return')
            if forced_ante_refund(street, x[2], amount, antes, {n:q.paid for n,q in h.players.items()},
                                  {n:q.stack for n,q in h.players.items()}, acted,
                                  [n for n,q in h.players.items() if q.folded]):
                antes[x[2]]-=amount
                h.ante_refunds.append(len(h.actions))
            else:
                invested[x[2]]-=amount
            p.paid-=amount
            h.actions.append((street,x[2],'return',amount)); continue
        if (x:=re.fullmatch(r'(.+) collected '+NUM+r' from pot',line)):
            h.players[x[1]].won+=integer(x[2]); h.actions.append((street,x[1],'collect',integer(x[2]))); continue
        if (x:=re.fullmatch(r'(.+): shows \[([^]]+)\].*',line)):
            hole(x[1],x[2]); h.reveals.append((len(h.actions),street,x[1],h.players[x[1]].cards)); showdown_evidence=True; continue
        if ': ' not in line: raise ValueError('unknown line: '+line[:80])
        name,action=line.split(': ',1); p=h.players[name]
        if action=='mucks hand':
            live=[n for n,q in h.players.items() if not q.folded]
            able=[n for n in live if not h.players[n].allin]
            closed=(all(n in acted and invested[n]==price for n in able) if len(able)>1
                    else not able or invested[able[0]]>=max(invested[n] for n in live))
            if street!=3 or len(live)<2 or p.folded or not closed:
                raise ValueError('muck outside completed showdown')
            showdown_evidence=True; continue
        if (x:=re.fullmatch(r'posts (the ante|small blind|big blind) '+NUM+r'( and is all-in)?',action)):
            typ=x[1]; amount=integer(x[2]); p.paid+=amount
            if x[3] and p.paid!=p.stack: raise ValueError('forced all-in inconsistent with stack')
            if typ!='the ante': invested[name]+=amount
            else: antes[name]+=amount
            if typ=='small blind': sb_name=name
            if typ=='big blind': bb_name=name
            p.allin=p.paid==p.stack; h.actions.append((street,name,typ,amount)); continue
        x=re.fullmatch(r'(folds|checks|calls|bets|raises)(?: '+NUM+r')?(?: to '+NUM+r')?( and is all-in)?',action)
        if not x: raise ValueError('unknown action: '+action[:80])
        typ=x[1]; amount=integer(x[2]) if x[2] else 0; target=integer(x[3]) if x[3] else None
        remaining=p.stack-p.paid; tocall=max(0,price-invested[name]); opponents=[q for n,q in h.players.items() if n!=name and not q.folded and not q.allin]
        # If everyone else is folded or all-in, a short posted BB can be
        # matched for its actual amount rather than the nominal blind.
        nominal_call=tocall
        if not opponents:
            tocall=max(0,max((invested[n] for n,q in h.players.items() if n!=name and not q.folded),default=0)-invested[name])
        can_raise=remaining>tocall and bool(opponents) and (name not in acted or price-acted[name]>=last_raise)
        israise=typ in ('bets','raises'); push=bool(x[4])
        # A forced all-in blind can still appear as a fold in PokerCraft.
        forced_fold=street==0 and p.allin and typ=='folds' and name not in acted
        if p.folded or (p.allin and not forced_fold) or street<0: raise ValueError('inactive actor')
        if (typ=='raises') != (target is not None): raise ValueError('invalid target')
        if (typ in ('checks','folds')) != (x[2] is None): raise ValueError('invalid amount')
        if typ=='checks' and tocall: raise ValueError('check facing bet')
        if typ=='calls' and (amount<=0 or amount not in (min(remaining,tocall),min(remaining,nominal_call))): raise ValueError('invalid call')
        if israise:
            total = target if typ=='raises' else invested[name]+amount
            if not can_raise or (typ=='bets') != (price==0) or total-price!=amount:
                raise ValueError('invalid raise')
            exhausted = total-invested[name]==remaining
            if amount<last_raise and not exhausted: raise ValueError('short raise without all-in')
            push = push or exhausted
        decision = not forced_fold and bool(tocall or can_raise)
        if decision and street>0: h.postflop_actors.add(name)
        if decision:
            if street==0:
                pro_stats.preflop(h,name,typ,first=name not in acted,raises=raises,callers=limpers,
                    voluntary=voluntary,aggression=aggression,clean_open=clean_open,can_raise=can_raise,tocall=tocall,push=push,
                    pending_reraiser=bool(raises==1 and any(
                        n!=opener and n!=name and not q.folded and not q.allin
                        and q.stack-q.paid>max(0,price-invested[n])
                        and (n not in acted or price-acted[n]>=last_raise)
                        and any(other!=n and not r.folded and not r.allin and r.stack-r.paid>max(0,price-invested[other]) for other,r in h.players.items())
                        and 0<(q.seat-p.seat)%h.table_size<(h.players[opener].seat-p.seat)%h.table_size
                        for n,q in h.players.items())))
                if typ in ('calls','raises'):
                    voluntary.add(name)
                if typ=='raises' and not raises:
                    clean_open=not limpers
                if name not in acted and raises==0 and limpers==0 and can_raise and tocall>0:
                    steal_events.append((name,None,typ,can_raise))
                    if typ=='raises':
                        steal_open=name
                if tocall and raises==1:
                    if h.table_size!=9:
                        p.mark('Fold vs open',typ=='folds')
                        p.mark('Call vs open',typ=='calls')
                    if steal_open and steal_open!=name and limpers==0:
                        steal_events.append((name,steal_open,typ,can_raise))
            elif street in (1,2,3) and continuation:
                label=('','Flop','Turn','River')[street]
                if name==continuation and not price and can_raise and not continuation_seen:
                    continuation_seen=True
                    if street>1:
                        p.mark(label+' cbet',typ=='bets')
                    if typ=='bets':
                        continuation_bettor=name
                if (street>1 and not street_raised and tocall and continuation_bettor and name!=continuation_bettor
                        and last_aggressor==continuation_bettor):
                    p.mark('Fold vs '+label+' cbet',typ=='folds')
        if street>0 and decision:
            pro_stats.postflop(p,name,street,typ,can_raise=can_raise,price=price,tocall=tocall,first=name not in acted,
                               checked=checked,preflop_aggressor=preflop_aggressor,delay=delay)
        if h.table_size==9:
            if not forced_fold:
                final_facts.record(h,name,street,typ,tocall=tocall,can_raise=can_raise,
                    first=name not in acted,raises=raises,callers=limpers,opener=opener,
                    aggressor=last_aggressor,preflop=preflop_aggressor,checked=checked,
                    cbet=None if street_raised else flop_bettor,push=push or (typ=='calls' and amount==remaining),price=price)
            if street==0 and typ=='calls': limpers+=1
            if street==1 and name==preflop_aggressor and typ=='bets': flop_bettor=name
        elif street==0 and decision:
            # Hand-level frequencies: only players who actually faced a decision.
            p.stats.setdefault('VPIP',(0,1)); p.stats.setdefault('PFR',(0,1))
            if typ in ('calls','raises') and amount>0:
                p.stats['VPIP']=(1,1)
            if typ=='raises': p.stats['PFR']=(1,1)
            if name not in acted and raises==0 and limpers==0 and can_raise: p.mark('RFI',typ=='raises')
            if name not in acted and raises==0 and tocall>0: p.mark('Limp',typ=='calls')
            if raises in (1,2) and can_raise: p.mark('3bet' if raises==1 else '4bet',typ=='raises')
            if raises==1 and limpers>0 and can_raise: p.mark('Squeeze',typ=='raises')
            if can_raise: p.mark('Push',israise and push)
            if raises==2 and opener==name and last_aggressor!=name and tocall>0:
                p.mark('Fold vs 3bet',typ=='folds'); p.mark('Call vs 3bet',typ=='calls')
            if tocall>0 and last_aggressor and h.players[last_aggressor].allin: p.mark('Call push',typ=='calls')
            if typ=='calls': limpers+=1
        elif street==1 and decision:
            if name==preflop_aggressor and not cbet_seen and price==0:
                p.mark('Flop cbet',typ=='bets'); cbet_seen=True
                if typ=='bets': flop_bettor=name
            if not street_raised and price>0 and flop_bettor and name!=flop_bettor and tocall>0 and last_aggressor==flop_bettor: p.mark('Fold vs flop cbet',typ=='folds')
            if name!=preflop_aggressor and preflop_aggressor and not h.players[preflop_aggressor].allin and not h.players[preflop_aggressor].folded and not cbet_seen and price==0 and can_raise: p.mark('Flop donk',typ=='bets')
        if street>0 and name in checked and tocall>0:
            if can_raise and h.table_size!=9: p.mark('Check raise',typ=='raises')
            checked.discard(name)
        # A re-raise by the original bettor is a new wager, never a new direct C-bet.
        if street>0 and typ=='raises': street_raised=True
        if typ=='folds': p.folded=True
        if typ=='checks': checked.add(name)
        if typ=='raises': amount=target-invested[name]
        if typ in ('calls','bets','raises'):
            if amount<0 or amount>remaining: raise ValueError('invalid contribution')
            p.paid+=amount; invested[name]+=amount
        if israise:
            new=invested[name]; increment=new-price
            if increment<=0: raise ValueError('non-increasing raise')
            if increment>=last_raise: last_raise=increment
            price=new; last_aggressor=name
            if street==0:
                if raises==0: opener=name
                raises+=1; limpers=0; preflop_aggressor=name; aggression.append(name)
        p.allin=p.paid==p.stack
        if push and not p.allin: raise ValueError('all-in inconsistent with stack')
        acted[name]=price; h.actions.append((street,name,typ,amount))
    if not (summary and seen_hole and pot_seen and 'Hero' in h.players and (sb_name or h.table_size==9) and bb_name): raise ValueError('incomplete hand')
    if sum(p.paid for p in h.players.values())!=h.pot or sum(p.won for p in h.players.values())+h.rake!=h.pot: raise ValueError('pot imbalance')
    if any(not 0<=p.paid<=p.stack for p in h.players.values()): raise ValueError('invalid contribution total')
    if any(p.folded and p.won for p in h.players.values()): raise ValueError('folded winner')
    for cap in {p.paid for p in h.players.values() if p.won}:
        if sum(p.won for p in h.players.values() if p.paid<=cap)>sum(min(p.paid,cap) for p in h.players.values()):
            raise ValueError('award exceeds eligible layers')
    ordered=sorted(h.players,key=lambda n: h.players[n].seat); b=ordered.index(bb_name); order=ordered[b+1:]+ordered[:b+1]; other=[n for n in order if n not in (sb_name,bb_name)]
    if h.table_size==9:
        final_facts.position_map(h,sb_name,bb_name,other)
    else:
        positions={0:[],1:['BTN'],2:['CO','BTN'],3:['UTG','CO','BTN'],4:['UTG','HJ','CO','BTN'],5:['UTG','UTG+1','HJ','CO','BTN'],6:['UTG','UTG+1','MP','HJ','CO','BTN'],7:['UTG','UTG+1','MP','MP+1','HJ','CO','BTN']}
        for n,pos in zip(other,positions.get(len(other),[])): h.players[n].position=pos
        h.players[sb_name].position='SB'; h.players[bb_name].position='BB'
    late=('CO','BTN','SB','BTN/SB')
    for actor,opening,action,legal_raise in steal_events:
        p=h.players[actor]
        if opening is None and p.position in late:
            p.mark('Steal',action=='raises')
        if opening is not None and h.players[opening].position in late and p.position in ('SB','BB'):
            p.mark('Fold vs Steal',action=='folds')
            p.mark('Call vs Steal',action=='calls')
            if legal_raise:
                p.mark('3Bet vs Steal',action=='raises')
    flop_players=set(); folded_pre=set()
    for st,n,typ,_ in h.actions:
        if st==0 and typ=='folds': folded_pre.add(n)
    if h.board: flop_players=set(h.players)-folded_pre
    live=[n for n,p in h.players.items() if not p.folded]
    # Explicit showdown evidence, or a complete river and closed final betting.
    # A balanced pot alone cannot establish showdown in a truncated history.
    complete_river=len(h.board)==5 and all(
        h.players[n].allin or (invested[n]>=price and (n in acted or sum(not h.players[q].allin for q in live)<=1))
        for n in live)
    for n in flop_players:
        p=h.players[n]
        showdown=False if p.folded or len(live)==1 else True if showdown_evidence or complete_river else None
        p.mark('WWSF',p.won>0)
        if showdown is not None:
            p.mark('WTSD',showdown)
            if n in h.postflop_actors: p.mark('WTSD postflop',showdown)
            if showdown: p.mark('W$SD',p.won>0)
    return h


SUMMARY_HEAD = re.compile(
    r"Tournament #(\d+), Mystery Battle Royale \$([0-9]+(?:[.,][0-9]{1,2})?), Hold'em No Limit")
SUMMARY_START = re.compile(r"Tournament started (\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})")
SUMMARY_FINISH = re.compile(r"You finished the tournament in (\d+)(?:st|nd|rd|th) place\.")
SUMMARY_PLAYERS = re.compile(r"(\d+) Players")


@dataclass(frozen=True)
class TournamentFinish:
    buyin: Decimal
    started: str
    players: int
    place: int


def tournament_finish(text):
    """Recognize only PokerCraft's standalone English Mystery Battle Royale summary."""
    text=text.lstrip()
    if not text.startswith('Tournament #'):
        return None
    lines = text.rstrip().splitlines()
    if 'Mystery Battle Royale' not in lines[0]:
        return None
    header = SUMMARY_HEAD.fullmatch(lines[0].strip())
    def match_one(pattern):
        found = [m[1] for line in lines if (m := pattern.fullmatch(line.strip()))]
        if len(found) != 1:
            raise ValueError('Malformed PokerCraft tournament summary')
        return found[0]
    if not header or int(header[1])<=0:
        raise ValueError('Malformed PokerCraft tournament summary')
    stamp = match_one(SUMMARY_START)
    datetime.strptime(stamp, "%Y/%m/%d %H:%M:%S")
    players, place = int(match_one(SUMMARY_PLAYERS)), int(match_one(SUMMARY_FINISH))
    if not 2 <= players <= 1000 or not 1 <= place <= players:
        raise ValueError('Invalid PokerCraft tournament result')
    # The rank row is a second, independent placement statement when present.
    hero_rows=[line for line in lines if re.search(r':\s*Hero,',line)]
    if hero_rows:
        rank=re.fullmatch(r'(\d+)(?:st|nd|rd|th)\s*:\s*Hero,\s*\$[0-9]+(?:[.,][0-9]{1,2})?',hero_rows[0].strip())
        if len(hero_rows)!=1 or not rank or int(rank[1])!=place:
            raise ValueError('Conflicting Hero placement in PokerCraft summary')
    return header[1], TournamentFinish(Decimal(limit_key(header[2])), stamp, players, place)

def texts(path, on_member_error=None):
    """Yield supported text streams; optionally report and skip malformed ZIP members."""
    budget=1_000_000_000
    def walk(data,name,depth):
        nonlocal budget
        if depth>5: raise ValueError('nested ZIP limit')
        if name.lower().endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                found=False
                for item in z.infolist():
                    if item.is_dir() or not item.filename.lower().endswith(('.txt','.zip')):
                        continue
                    found=True
                    if item.file_size>100_000_000 or item.file_size>budget:
                        raise ValueError('archive size limit')
                    budget-=item.file_size
                    member=name+'!'+item.filename
                    try:
                        yield from walk(z.read(item),member,depth+1)
                    except (ValueError,RuntimeError,OSError,zipfile.BadZipFile) as error:
                        if on_member_error is None:
                            raise
                        on_member_error(member,error)
                if not found: raise ValueError('no supported TXT or ZIP members')
        elif name.lower().endswith('.txt'):
            yield name,data.decode('utf-8-sig')
        else:
            raise ValueError('expected TXT or ZIP input')
    p=Path(path)
    if p.stat().st_size>100_000_000: raise ValueError('input size limit')
    yield from walk(p.read_bytes(),p.name,0)

HAND_START = re.compile(r'(?im)^[ 	]*(Poker Hand #)')


def hands(text, *, include_other=False):
    """Split lazily without keeping a second copy of every hand in a TXT member."""
    start=None
    keep=False
    for marker in HAND_START.finditer(text):
        end=marker.start()
        if keep:
            yield text[start:end].strip()
        start=end
        keep=include_other or text[marker.end():marker.end()+2].lower()=='br'
    if keep:
        yield text[start:].strip()
