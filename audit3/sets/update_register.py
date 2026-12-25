#!/usr/bin/env python3
"""Add row-specific Stage III evidence to Stage II register, never overwrite prior statuses."""
import csv,json,gzip,argparse
from pathlib import Path
from collections import Counter
def rec(p):
    with gzip.open(p,'rt')as f:yield from map(json.loads,f)
def make(previous,base,run,diag,out):
    d=json.load(open(diag));dif={r['key']:r['diagnosis'] for r in d['rows']}
    keys={r['key'] for i in range(4) for r in rec(run/f'sets{i}'/'actual_ids.jsonl.gz')}
    def pick(*parts):return sorted(k for k in keys if any(k.startswith(x) for x in parts))
    def tag(ks):
        c=Counter(dif.get(k,'raw_equal') for k in ks)
        return 'candidate1 (10000 HH); '+str(len(ks))+' native query keys '+str(dict(c))+'; frozen-v2/postfreeze-candidate1.json.gz; exact raw or separately declared contract, no V2 edits'
    def ref(*p):return tag(pick(*p))
    rules={}
    def add(g,k,p,n='Scope only. UI combinations/persistence/edge semantics outside these requests remain open.'):
        rules[(g,k)]=(p,n)
    g='global filter'
    for k,p in [('stage Rush/Final',('stage:',)),('position incl BTN/SB',('position:',)),('date_from inclusive',('date_from:',)),('date_to exclusive',('date_to:',)),('period presets all,1,7,30,90,custom',('period:',)),('buyin exact nominal',('buyin:',)),('min_bb effective inclusive',('effective:ge:',)),('max_bb effective exclusive',('effective:lt:',)),('bb_from/to posted inclusive',('posted:',)),('legacy level',('level:',))]:add(g,k,ref(*p))
    g='research option'
    for pre in ('limp','open','call_open','threebet','fourbet','squeeze','fold_threebet','push','call_push','open_push','cold_call','rejam','call_direct_push','fold_fourbet'):add(g,'pre_event='+pre,tag([k for k in keys if k=='pre:'+pre]))
    for p in ('unraised','single','threebet','fourbet','reraised'):add(g,'pots='+p,tag([k for k in keys if k=='pot_type:'+p]))
    for st in ('flop','turn','river'):add(g,'post_street='+st,ref('post:'+st+':'),'Street-specific native action filters only; combinations of street existence and decisions may differ.')
    for action in ('bets','checks','calls','raises','folds','cbet','fold_cbet','check_raise','missed_cbet','delayed_cbet','turn_probe'):add(g,'post_action='+action,tag([k for k in keys if k.startswith('post:') and k.endswith(':'+action)]),'Missed CBet on turn/river not exposed; delayed/probe meaningful on turn; no claim of arbitrary cross-products.')
    for rel in ('ip','oop'):add(g,'relative='+rel,tag([k for k in keys if k.startswith('relative:') and k.endswith(':'+rel)]),'Relative used line tree; policy adapted decision-prefix (not all research combinations).')
    for s in ('won','lost','flat'):add(g,'outcome='+s,tag(['outcome:'+s]))
    for s in ('yes','no'):add(g,'showdown='+s,tag(['showdown:'+str(s=='yes')]))
    g='research filter'
    for k,p in [('table_players 2..9',('seats:',)),('opponent sole position',('vs_positions:',)),('net_min/max',('net:',)),('holding all 169',('holding:',)),('tree AND/OR/NOT',('tree:','combo:'))]:add(g,k,ref(*p))
    add(g,'delta_min/max','Comparator supplementary 21 native chip delta and 21 BB delta requests: actual−EV; 84/84 total numeric filters membership/order match underlying factual rows, 43/84 match primary including net; conditional/strict estimand differs','Independent math and filtering evidence distinct; separate EV model not retuned; exact arbitrary bounds untested.')
    g='line kind'
    for k,p in [('line',('line:',)),('heroRole',('roles:',)),('position',('tree:union-position',)),('limped',('limped:',)),('seen',('seen:',)),('acted',('acted:',)),('exit',('hero_exit:',)),('ip',('relative:',)),('oop',('relative:',)),('middle',('relative:',)),('split',('split:',)),('net',('tree:negated-intersection',))]:add(g,k,ref(*p),'Only listed native-mapped query paths; role stack and history scope do not prove all tree-node variants.')
    add(g,'allin','Comparator native research.tree.kind=allin/NOT: Rush 1624/4754, Final 1713/1909; all 4 exact sets and ordered IDs vs frozen-v2','Instantaneous full-stack event distinct from History final contribution by explicit label; other combinations untested.')
    g='line role'
    for k in ('any','first','open','limp','call','3bet','4bet','last','push','reply'):add(g,k,ref('role:'+k+':','roles:'+k),'Role scope uses opponent stack filter / Hero-role node. Position narrows candidates before ambiguity; no exhaustive arbitrary role bounds.')
    g='line composition'
    for k,p in [('AND',('combo:','tree:contradiction')),('OR',('tree:union-position',)),('NOT',('tree:contradiction','tree:negated-intersection')),('street sequence',('line:',)),('action actors',('line:',)),('strict/exact sequence vs patterns',('line:',))]:add(g,k,ref(*p))
    g='hand history filter'
    for k,p in [('street',('hero_exit:',)),('action',('hero_exit:',)),('pot_type',('pot_type:',)),('outcome',('outcome:',)),('showdown',('showdown:',)),('allin',('allin:',)),('hero_card',('hero_cards:',)),('hero_card2',('cards:',)),('seats',('seats:',)),('net_min',('net:ge:',)),('net_max',('net:le:',)),('search hand ID/cards/position',('search:',))]:add(g,k,ref(*p),'Scope controlled; Full stack committed = final retained contribution for history (not all-in event). Arbitrary combinations/UI persistence untested.')
    for k in ('ev_min','ev_max','delta_min','delta_max'):add(g,k,'EV supplement 94 queries, 48 native mappings + comparator further numeric diagnostics; direct primary strict mismatch classified conditional EV and delta sign','Primary strict EV not same estimand as retrospective known-final participants. Coverage/unknown must remain explicit.')
    for k in ('sort played/net/ev/effective/position ASC/DESC','chips/BB units and sort'):add(g,k,'candidate1 actual_ids: numeric net/effective/time, net BB, both directions, both stages: all monotonic with stable ID ASC; position native preflop ordering, not lexical; EV native 8 stage×unit×direction rankings, zero metric inversions or ID tie violations, including stored fallback','Sorting tie rules not substituted into frozen V2; EV strict null-order differs from stored fallback sorting.')
    add(g,'pagination','Comparator native sentinel page loops for all, stage, pre:open, sort:net:desc, holding:AA versus full IDs; Qt rendered sample capture','Not all filters or virtual replay state navigation.')
    g='stack analytics'
    add(g,'role-bound effective stack',ref('role:'),'Native role-cell mapping tests effective range via two adjacent cells (edge=1), with unique/ambiguous states; not all 1172 frozen role bins executed.')
    add(g,'role sole/first/open/limp/call/3bet/4bet/last/push/reply/aggressor',ref('role:'),'Aggressor preflop role is not exposed; statement concerns other native role stack paths only.')
    add(g,'opponent position',ref('role:'),'Independent positional aliases and candidate restriction before ambiguity checked; no arbitrary multi-opponent position tree combinations.')
    add(g,'unknown/ambiguity buckets',tag([k for k in keys if k.startswith('role:') and k.endswith(':ambiguous')]),'Explicit multiple-role candidates covered, absent/missing stack not clickable and mostly no unknown starting stacks in valid corpus.')
    add(g,'positions',ref('position:'));add(g,'stacks',ref('stack:'));add(g,'cross-tab',ref('cross:'),'Exact membership for fixed stage×position×stack; not arbitrary selected multi-cell UI state.')
    add(g,'hand list',ref('cross:','role:'),'Native source history membership only; actual row graph and replay interactions not exhaustively tested.')
    g='reports/graphs'
    for k in ('hands count','chip net','BB/100','showdown/non-showdown/unclassified net','cumulative and range graphs','BB/chips/USD and units'):
        add(g,k,'candidate1 postfreeze_v2 exact actual chip/BB graph prefix at every displayed index; integration surfaces actual net/BB/SD/NSD and overall counts','Range graph last-X, filtered graphs for every context, missing SD class and all currency/units not necessarily exercised.')
    for k in ('all-in EV chips','EV BB/100','coverage status'):
        add(g,k,'Frozen strict EV groups and graph; math postfreeze reports alternate retrospective model; overview differences preserved','Conditional/full-known EV and strict EV differ; do not mark absolute PASS or complete graph coverage.')
    for k in ('ROI','currency/financial coverage','fees/entry/rewards/bounties'):
        add(g,k,'Candidate1 612 summaries, separate math and integration checks cost/payout/place/start/playercount; observed 5 buyins; exact report aggregate','Non-USD, unknown or incomplete summaries and separate bounty components not all covered by this evidence.')
    g='sessions'
    for k in ('gap grouping','both stages session counts','duration and volume','financial coverage'):add(g,k,'candidate1 native 300 session rows exact for tournament start gap >1800 by independent raw summary start; ID, start/end,duration,hands,tournaments,profit','Alternative observed hand-group model 103 vs 205 not equivalent. Incomplete time, partial archives, date UI still not proven.')
    g='tournaments and Rush→Final'
    add(g,'tournament ID search',ref('tournament:'),'Exact observed tournament history IDs; not every search widget or sort.')
    add(g,'first observed vs actual start','Candidate1 sessions/tournament start raw summary read; 612 summary starts compared by integration','First observed and actual may differ in partial import, not universally verified.')
    g='data and operation scope'
    add(g,'native input hand history','607 rejected input baseline → 10000/10000 in candidate1; immutable full HH corpus','Independent generator confirms valid syntax and chips; not all external exports or archive formats.')
    add(g,'summary parsing','612 summary costs/payouts/places/start/player-count compared (integration surfaces)','Other currencies, partial/conflicting/malformed summaries remain outside evidence.')
    add(g,'Rush/Final/unknown stage',ref('stage:'),'Rush/Final exact via synthetic grammar; unknown stage not present in corpus.')
    add(g,'limit normalization',ref('buyin:'),'Five exact synthetic nominal USD limits; other currencies/alias formats open.')
    rows=list(csv.DictReader(open(previous),delimiter='\t'));cols=list(rows[0])+['stage3_evidence','stage3_status','stage3_remaining']
    changed=0
    with open(out,'w',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,fieldnames=cols,delimiter='\t',lineterminator='\n');w.writeheader()
        for row in rows:
            v=rules.get((row['group'],row['key']))
            if v:changed+=1;row.update(stage3_evidence=v[0],stage3_status='ADDITIONAL_BOUNDED_EVIDENCE',stage3_remaining=v[1])
            else:row.update(stage3_evidence='No row-specific additional receipt recorded by role 4; retain prior evidence.',stage3_status='RETAIN',stage3_remaining=row['remaining_gap'])
            w.writerow(row)
    print(len(rows),changed)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('previous',type=Path);p.add_argument('base',type=Path);p.add_argument('run',type=Path);p.add_argument('diag',type=Path);p.add_argument('out',type=Path);a=p.parse_args();make(a.previous,a.base,a.run,a.diag,a.out)
