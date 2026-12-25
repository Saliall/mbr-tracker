"""Join immutable Stage-I evidence with verified Stage-II receipts; no status upgrading by association."""
from collections import Counter
from pathlib import Path
import csv
import json

ROOT=Path(__file__).resolve().parents[2]
DIR=ROOT/'audit2/gaps'
# Each cell: risk on this axis; independent adversarial test design. Key substituted only where specific.
AXIS={
'global filter':('stale or leaked scope', 'Fix clock, construct hands on each edge. Apply/reapply/reload; compare exact visible IDs at each step.'),
'research option':('action credited to wrong player or decision', 'Raw prefix oracle: one positive, a nearby negative and varying global constraints; compare sorted IDs.'),
'research filter':('admissible range or scope wrong', 'Use adjacent inclusive/exclusive boundaries and unknowns, compare literal raw IDs and union/complement.'),
'line kind':('matching unrelated street/player', 'Change the target line fact while holding adjacent streets, seats and all filters fixed. Inspect exact ID inclusion and negation.'),
'line role':('identity substituted by final aggressor/last action', 'Permute actors in prefixes with limps, cold-calls, re-raises, stack-outs; compare this role to source seat IDs per street.'),
'line composition':('unrelated actors/events satisfy a conjunction', 'Construct noncommuting street/action pairs, duplicated predicates, known/unknown; enumerate expected IDs before execution.'),
'hand history filter':('wrong row provenance, ordering or units', 'Record exact source list on both sides of key boundaries including ties/missing; compare all pages and reverse ordering.'),
'profile local context':('displayed eligible hands differ from actual context', 'Use matched pairs differing only on this local context. Check exact eligible/hit IDs, cell total, then click through matrix/history.'),
'popup template':('base scope or aggregation swaps denominators', 'Check actual default plus manual scope against raw prefix counts; then each optional axis, conflicting global filter, matrix and replay.'),
'advanced cbet':('a bet at another decision counted instead', 'Replay a raw street trace with miss, raise, intervening caller/fold, and equal-size boundary; compare decision IDs before hand rollup.'),
'stack analytics':('bin depends on wrong stack, actor, or eligibility', 'Split hand-start stacks around edges, compare raw signed net/BB, exact cells and disjoint unions; include ambiguous opponents.'),
'reports/graphs':('aggregation ignores weighting, null values, unit or scope', 'Sum per-hand chips and fractions, or tournament cents once per ID; compare each chart point, window and exclusion with ledger.'),
'tournaments and Rush→Final':('observed history mistaken for proven start/finish', 'Independently match raw first Final, preceding Rush and summary. Include short roster, conflicting chronology and date boundaries.'),
'sessions':('session chosen by hand timestamps instead of tournament start; duplicate or omitted group', 'Group original report starts; independently enumerate membership, places, costs, durations, stage pages; include exact-gap and missing timestamp cases.'),
'leak tracker':('saved denominator/time window differs from evaluation scope', 'Generate known opportunity counts at threshold ±1 on two databases; snapshot before/after edit, changes in volume and replay.'),
'replayer':('reveals wrong moment, source ID or hidden cards', 'Preserve ordered source list; inspect selected entry and before/after frames on a split-pot or hidden-card hand, switch and return.'),
'decision retrospective laboratory':('model outcome presented as observed or as valid outside assumptions', 'Small source prefix with analytically known player contributions and available actions; perturb one required assumption; assert result or explicit rejection.'),
'data and operation scope':('original records or scope changed silently', 'Take signed synthetic source inventory; exercise action on two separate data sets and compare raw rows, conflicts, progress and user-visible result.'),
}
# Name the actual unresolved adversarial boundary per feature, independent of status.
OPEN={}
def add(group,terms):OPEN.update({(group,k):v for k,v in terms.items()})
add('global filter',{'period presets all,1,7,30,90,custom':'midnight and crossing the calendar year in host timezone','legacy level':'missing level and same level at distinct posted blinds','applied vs draft':'change draft twice without Apply, switch tab, then reset','preset import/export/reset':'round trip nested old-version preset plus incompatible current scope','archive scope date+buyin only':'tournament spanning midnight with date and conflicting hand-level filters','local session/leak/decision scope':'same hand ID through 3 entry paths with mutually conflicting filters'})
add('research filter',{'opponent sole position':'same position requested when there are two plausible opponents','relative requires street':'IP/OOP with no street vs no Hero decision on specified street'})
add('profile local context',{'pot':'4bet+ vs 3bet after short raise','result':'missing net, missing WTSD, folded Hero vs showdown','opener':'first raiser vs first-in after limp','aggressor/context_stat':'which raise preceding a specific stat, not last of hand','pusher':'direct shove vs intervening caller','push_depth':'short pusher vs long third player','sizing':'2.25BB/3BB exactly, already-posted SB and re-raises','street':'selected position street without IP/OOP','direct':'cold caller between open and Hero','pin/hover':'empty cell after pinned nonempty cell','AGG factor/share':'0 calls vs 0 bets; ratio vs percentage','sample distribution':'missing hole cards vs absent opportunities'})
add('stack analytics',{'hero starting stack':'raw stack before forced posts and changing blind unit','role-bound effective stack':'three-way: deepest versus named shorter opponent','role sole/first/open/limp/call/3bet/4bet/last/push/reply/aggressor':'role collision: Hero, other eligible/opponent(s), non-actor','opponent position':'same role with different position or no recorded seat','role street':'different street aggressors; equal names on adjacent streets','custom positive BB boundaries':'exact edge/float fractional edge and adjacent values','unknown/ambiguity buckets':'role absent vs missing stack vs two equally eligible actors','positions':'BTN/SB vs BTN on changing table sizes','stacks':'archive-backed exact class membership across stages','cross-tab':'joint membership (position, stack) vs independent marginal tests','chosen multi cells':'deduplication and OR across discontiguous selected bands','hand share':'numerator against included rather than full archive','weighted rate':'sum hits/opps and per-hand BB, not mean of row percentages','row graph':'same scoped hands in native/chip units over multiple windows','hand list':'multi-cell selections and pagination'})
add('reports/graphs',{'all-in EV chips':'side pots, missing cards, odd chips, multi-street runouts','EV BB/100':'coverage and per-hand blind convertibility with nonuniform BB','showdown/non-showdown/unclassified net':'incomplete numeric net inside nonempty subset hides a loss','volume days':'source timestamp at day boundary and missing hand date','compare by position/stack':'thinned window and union of bins under varying posted blinds','fees/entry/rewards/bounties':'difference between combined cash payout and separate unobserved components'})
add('tournaments and Rush→Final',{'tournament ID search':'substring vs exact, overlapping IDs, reset after pagination','sort columns':'ties and NULL values in numeric and text columns','starting stack BB/chips':'first observed hand not first Final; variable BB and equal timestamps','bins and day':'exact chip/BB thresholds; a tournament crossing midnight','confirmed vs probable':'broken continuity, small roster, identical time, partial copy','daily and cumulative outcomes':'different scoring populations for daily and total; late import changes first observed day','first Final replay / all tournament hands':'unusable first Final vs available later hands'})
add('sessions',{'gap grouping':'gap equality and consecutive starts chained, not first-of-session span','date/day selector':'over-midnight session with another session starting on that day','both stages session counts':'complete membership when stages are interleaved or unclassified','incomplete time':'summary-only, missing/malformed/min==max timestamps and provisional starts','duration and volume':'zero duration, interleaved tournaments, measured span vs time actively playing','financial coverage':'missing report or conflicting amount in otherwise complete group','session history/pagination':'all IDs across each page on both stages vs full session count'})
add('leak tracker',{'goal thresholds':'exactly equal vs just above/below without display rounding','weighted progress':'unequal baseline and new opportunity counts with 0-opportunity days','pinned overview':'immediate refresh on DB switch or edited goal','edit/archive/restore':'identity and scope survive archive/restore and changed settings','drilldown and replay':'baseline vs current period and return from replay'})
add('replayer',{'all source paths history/profile/popup/tournament/review':'all originating paths after live scope changes','known cards vs hidden':'unrevealed opponent mucked on river compared with genuine showdown','timeline chips/returns/sidepots':'uncalled amounts, multiple unequal stacks, tie payout order','exact decision moment/return':'two Hero decisions on same street; restore previous selection'})
add('decision retrospective laboratory',{k:v for k,v in [('Final archived decisions only','otherwise identical Rush and Final raw hands'),('observed prefix and action availability','short all-in between two full raises'),('pot odds / eligible pot / amount to call','short Hero unable to win deeper side layer'),('recorded ranges and exact equity','unknown blocker vs known folded card and model overlap'),('known-card/all-in EV distinction','hypothetical call EV vs historical stored all-in EV'),('ICM rule profile and assumptions','unknown payout profile vs explicitly hypothetical profile'),('bounty/partial monetary gap','hidden bounty and missing payouts cannot be priced as known'),('advanced 100-hand batch','valid/unsupported mix and repeated source decision'),('resumable ranked scan/receipt','resume after archive mutation and filtered-out source'),('unsupported/incomplete rosters','missing stack/seat/payout makes inference unsupported'),('no verified PokerOK payout profile','unverified operator rule must stay labelled hypothetical'),('source replay/return','same hand containing multiple decision indices')]})
add('data and operation scope',{'database catalogue/switch/backup/restore':'stale result during restore and switching copies with duplicate hand IDs','manual updater':'canceled update, stale existing EXE or invalid checksum'})

def target(group,key):
    if group=='research option':return f'{key}: one-action change in a multiway line or preceding initiative'
    if group=='popup template':return f'{key}: explicit default population vs local axes, matrix/replay under a conflicting global scope'
    if group=='line role':return f'{key}: eligible role actor on requested street vs identical action by another seat'
    if group in ('line kind','line composition','hand history filter','advanced cbet'):return f'{key}: matching against the same hand/prefix vs an adjacent event; tie, unknown and boundary handling'
    return OPEN.get((group,key),f'{key}: interaction with empty/ambiguous, conflicting and mixed-stage populations')

def load(name):
    with (ROOT/'audit'/f'{name}_REGISTER.tsv').open() as f:return list(csv.DictReader(f,delimiter='\t'))

def main():
    receipts=json.loads((DIR/'receipts.json').read_text());groups=load('FEATURE');stats=load('STAT');assert len(groups)==len({(r['group'],r['key']) for r in groups})==273;assert len(stats)==57
    for category,records in [('FEATURE',groups),('STAT',stats)]:
        rows=[]
        for n,r in enumerate(records,2):
            group=r['group'];key=r['key'];prev=r['audit_status'];prior=f'audit/{category}_REGISTER.tsv:{n}'
            if category=='FEATURE':
                risk,method=AXIS[group];gap=target(group,key);risk=f'{key}: {risk}'
                prior+=(' group-level source / adjacent tests only; no row-specific exhaustive claim' if prev.startswith('PARTIAL') else ' as-bounded Stage-I evidence (see referenced row)')
            else:
                risk=f'{key}: wrong opportunity on rare prefix or multi-decision hand';method='Rebuild opportunities, hits and decision multiplicity directly from raw street actions; vary forced all-ins, short raises, prior voluntary investment, and resulting stage.';gap=f'{key}: rare adverse prefixes and alternative interpretations beyond Stage-I raw validation'
            rec=receipts.get(f'{category}:{group}:{key}',{});rows.append([group,key,prior,prev,rec.get('evidence','None; no independent Stage-II item-specific receipt.'),rec.get('status','RETAIN'),rec.get('limit',gap),risk,method]);
        with (DIR/f'{category}_REGISTER.tsv').open('w') as f:
            w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(['group','key','stage1_evidence','stage1_status','stage2_receipt','stage2_change','remaining_gap','risk','independent_method']);w.writerows(rows)
        print(category,dict(Counter(r[5] for r in rows)))

if __name__=='__main__':main()
