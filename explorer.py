"""Read-only desktop analytics. Caller owns the SQLite snapshot."""
from math import ceil
from limit_key import limit_key
from ev_coverage import sql as coverage_sql, uncovered, missing_status
import sqlite3
from performance_indexes import hero_ledger
from research_filters import ACTIONS, match, raises_if_action, showdown_bucket
from popup_stats import contextual, frequencies, results, result_case, with_wtsd
from cbet_stats import filter_scope as cbet_filter_scope, report as cbet_report, register as register_cbet
from stack_analytics import filter_scope as stack_filter_scope, report as stack_report, band_expr


STAGE_SCOPE = " FROM hands h JOIN players p ON p.hand_id=h.id AND p.name='Hero' WHERE h.stage=?"


def scope(f, *, batch_actions=False, session_ids=None):
    stage = f['stage']
    if stage not in ('rush', 'final'):
        raise ValueError('Invalid stage')
    q = STAGE_SCOPE
    args = [stage]
    if session_ids is not None:
        import json
        q += ' AND h.tournament IN (SELECT value FROM json_each(?))'
        args.append(json.dumps(session_ids))
    for key, expr in [('buyin', 'h.buyin='), ('level', 'h.level='),
                      ('min_bb', 'p.effective_bb>='), ('max_bb', 'p.effective_bb<'),
                      ('date_from', 'h.played>='), ('date_to', 'h.played<'),
                      ('position', 'p.position='),
                      ('seats', '(SELECT count(*) FROM players WHERE hand_id=h.id)=')]:
        v = f.get(key)
        if v not in (None, ''):
            q += ' AND ' + expr + '?'
            args.append(int(v) if key == 'seats' else limit_key(v) if key == 'buyin' else v)
    from blind_filter import posted_bounds
    for term,value in posted_bounds(f.get("bb_from"),f.get("bb_to")):
        q+=" AND "+term;args.append(value)
    if depth := f.get("profile_depth"):
        bounds={"under10":(None,10),"mid10":(10,20),"mid20":(20,40),"over40":(40,None)}
        if not isinstance(depth,str) or depth not in bounds:
            raise ValueError("Invalid profile stack band")
        low,high=bounds[depth]
        for op,value in ((">=",low),("<",high)):
            if value is not None:
                q+=" AND p.effective_bb"+op+"?"
                args.append(value)
    q,args=match(q,args,f.get("research"),batch_actions=batch_actions)
    q,args=contextual(q,args,f.get("popup_scope"))
    q,args=stack_filter_scope(q,args,f.get("stack_filter"))
    q,args=cbet_filter_scope(q,args,f.get("cbet_filter"))
    if f.get("leak_window") is not None or f.get("leak_direct_sample"):
        from leak_tracker import window_scope
        return window_scope(q,args,f)
    return q,args


def hand_filters(q, args, f):
    """Reusable predicates before count/order/pagination, with fixed SQL only."""
    from math import isfinite
    import re
    for card in (f.get('hero_card',''),f.get('hero_card2','')):
        if card:
            if not isinstance(card,str) or not re.fullmatch(r'[2-9TJQKA][cdhs]',card,re.I):
                raise ValueError('Enter an exact Hero card such as As or 9h')
            q+=" AND mbr_dealt_has(h.raw,?)"
            args.append(card[0].upper()+card[1].lower())
    if f.get('hero_card') and f.get('hero_card2') and f['hero_card'].lower()==f['hero_card2'].lower():
        q+=' AND 0'
    street=f.get('street','')
    action=f.get('action','')
    streets={'preflop':0,'flop':1,'turn':2,'river':3}
    if street:
        if street not in streets or action not in ('','folds','checks','calls','bets','raises'):
            raise ValueError('Invalid street or action filter')
        q+=" AND EXISTS (SELECT 1 FROM json_each(h.actions) a WHERE json_extract(a.value,'$[0]')=? AND json_extract(a.value,'$[1]')='Hero'"
        args.append(streets[street])
        if action:
            q+=" AND json_extract(a.value,'$[2]')=?"
            args.append(action)
        else:
            q+=" AND json_extract(a.value,'$[2]') IN ('folds','checks','calls','bets','raises')"
        q+=")"
    if f.get('pot_type'):
        pot={'unraised':'=0','single':'=1','reraised':'>=2'}.get(f['pot_type'])
        if pot is None: raise ValueError('Invalid pot type')
        q+=" AND (SELECT COUNT(*) FROM json_each(h.actions) a WHERE json_extract(a.value,'$[0]')=0 AND json_extract(a.value,'$[2]')='raises')"+pot
    for field in ('allin','showdown'):
        value=f.get(field)
        if not value: continue
        if value not in ('yes','no'): raise ValueError('Invalid result filter')
        if field=='allin':
            pred="EXISTS (SELECT 1 FROM players ap WHERE ap.hand_id=h.id AND ap.folded=0 AND ap.stack>0 AND ap.paid=ap.stack)"
            q+=" AND "+('NOT ' if value=='no' else '')+pred
        else:
            q+=" AND "+showdown_bucket()+"='"+("showdown" if value=="yes" else "non_showdown")+"'"
    outcome=f.get('outcome')
    if outcome:
        cond={'won':'h.net>0','lost':'h.net<0','flat':'h.net=0'}.get(outcome)
        if not cond: raise ValueError('Invalid net result filter')
        q+=' AND '+cond
    # Numeric EV fallback is retained for diagnosis, not evidence that a
    # hand belongs in an EV-value or luck-difference band.
    if any(f.get(k) not in ('', None) for k in ('ev_min','ev_max','delta_min','delta_max')):
        q += " AND h.ev_status IN ('actual','river','adjusted')"
    for name,column in [('net_min','h.net'),('net_max','h.net'),('ev_min','h.ev'),('ev_max','h.ev'),
                        ('delta_min','(h.net-h.ev)'),('delta_max','(h.net-h.ev)')]:
        v=f.get(name)
        if v not in ('',None):
            value=float(v)
            if not isfinite(value): raise ValueError('Invalid numeric result filter')
            q+=' AND '+column+('>=?' if name.endswith('_min') else '<=?')
            args.append(value)
    return q,args

def selection_results(c, q, args, stat, outcome, compare):
    """Apply the ledger before pagination. Count decisions, settle each hand once."""
    from cbet_stats import contribute, finish, sample
    fields = "SELECT h.id,h.net,h.ev,h.bb,h.ev_status"
    current, eligible = sample(), sample()
    hits = opportunities = 0
    if stat:
        sql = ("SELECT b.net,b.ev,b.bb,b.ev_status,sum(x.hits),sum(x.opps) FROM (" +
               fields + q + ") b JOIN stats x ON x.hand_id=b.id AND x.name='Hero' "
               "AND x.stat=? AND x.opps>0 GROUP BY b.id")
        for net, ev, bb, status, n, d in c.execute(sql, [*args, stat]):
            hits += n
            opportunities += d
            if compare:
                contribute(eligible, net, ev, bb, status)
            if outcome == "opportunities" or (n > 0 if outcome == "hits" else d > n):
                contribute(current, net, ev, bb, status)
    else:
        for _, net, ev, bb, status in c.execute(fields + q, args):
            contribute(current, net, ev, bb, status)
    finish(current)
    finish(eligible)
    return dict(current=current, eligible=eligible if compare else None,
                hits=hits, opportunities=opportunities, outcome=outcome if stat else None)


def page(c, q, args, f):
    args = list(args)
    if search := f.get('search'):
        if not isinstance(search,str) or len(search)>80:
            raise ValueError('Invalid hand search')
        q += " AND (instr(lower(h.id),?) OR instr(lower(p.cards),?) OR instr(lower(p.position),?))"
        args.extend([search.strip().lower()]*3)
    q,args=hand_filters(q,args,f)
    outcome = None
    if f.get('stat'):
        outcome = f.get('stat_outcome', 'hits' if f.get('hits') else 'opportunities')
        predicates = {'hits':'x.hits>0', 'opportunities':'x.opps>0', 'missed':'x.opps>x.hits'}
        if not isinstance(outcome,str) or outcome not in predicates:
            raise ValueError('Invalid statistic outcome')
    compare = f.get('summary_only') is True
    cohort = None
    if compare or f.get('cohort') is True:
        cohort = selection_results(c, q, args, f.get('stat'), outcome, compare)
        if compare:
            return cohort
    if f.get('stat'):
        q += (" AND EXISTS (SELECT 1 FROM stats x WHERE x.hand_id=h.id AND x.name='Hero'"
              f' AND x.stat=? AND {predicates[outcome]})')
        args.append(f['stat'])
    sql = """SELECT h.id,h.played,h.stage,h.tournament,p.position,h.net,h.ev,h.bb,h.ev_status,
             p.effective_bb,p.cards,h.board,(SELECT count(*) FROM players WHERE hand_id=h.id) seats"""
    if f.get('compact_history') is True:
        sql += ", h.actions, (SELECT json_group_object(x.name,x.position) FROM players x WHERE x.hand_id=h.id) roster"
    unit='' if f.get('chips', True) is True else '*1.0/NULLIF(h.bb,0)'
    ordering={'played':'h.played','net':'h.net'+unit,'ev':'h.ev'+unit,
              'effective':'p.effective_bb',
              'position':"""CASE p.position WHEN 'UTG' THEN 1 WHEN 'UTG+1' THEN 2
               WHEN 'MP' THEN 3 WHEN 'MP+1' THEN 4 WHEN 'HJ' THEN 5 WHEN 'CO' THEN 6
               WHEN 'BTN' THEN 7 WHEN 'BTN/SB' THEN 8 WHEN 'SB' THEN 9 WHEN 'BB' THEN 10 END"""}
    sort=f.get('sort','played')
    off=f.get('offset',0)
    if not isinstance(sort,str) or sort not in ordering:
        raise ValueError('Invalid hand sort field')
    if type(off) is not int or not 0<=off<=10000000:
        raise ValueError('Invalid hand page')
    column=ordering[sort]
    direction='DESC' if f.get('descending',True) is True else 'ASC'
    # Pin the chronological page to the chronological index; the exact count
    # above retains its own plan. Tournament LEFT JOINs remain untouched.
    order_scope = q.replace(" JOIN players p ", " CROSS JOIN players p ",1) if sort=='played' and ' WHERE h.stage' in q else q
    if isinstance(f.get('research'),dict) and f['research'].get('tree'):
        # The exact count already has to evaluate every matching hand. For
        # complex trees reuse that eligibility and sort key in the same SQL
        # snapshot, and fetch full hand/roster data only for the visible page.
        query=(f"WITH picked AS MATERIALIZED (SELECT h.id, {column} sortvalue"+q+
               f"), visible AS (SELECT id,sortvalue FROM picked ORDER BY sortvalue {direction} NULLS LAST,id LIMIT 100 OFFSET ?),"
               " totals AS (SELECT count(*) total_count FROM picked) "+
               sql+", totals.total_count FROM totals LEFT JOIN visible v ON 1 LEFT JOIN hands h ON h.id=v.id "
               "LEFT JOIN players p ON p.hand_id=h.id AND p.name='Hero' "+
               f"ORDER BY v.sortvalue {direction} NULLS LAST,v.id")
        rows=c.execute(query,[*args,off]).fetchall()
        count=rows[0]['total_count']
    else:
        count = c.execute('SELECT count(*)' + q, args).fetchone()[0]
        rows = c.execute(sql + order_scope + f' ORDER BY {column} {direction} NULLS LAST, h.id LIMIT 100 OFFSET ?', [*args, off])
    import json
    decoded=[]
    for row in rows:
        item=dict(row)
        item.pop('total_count',None)
        if item['id'] is None:
            continue
        for key in ('cards','board'):
            item[key]=json.loads(item[key] or '[]')
        if f.get('compact_history') is True:
            item['actions']=json.loads(item['actions'] or '[]')
            item['roster']=json.loads(item['roster'] or '{}')
        decoded.append(item)
    return dict(count=count, rows=decoded, **({'cohort': cohort} if cohort else {}))


def profile_projection(positions, stats, chosen):
    """The Player Profile needs the same aggregates, not sorted cumulative points."""
    selected = [r for pos,r in positions.items() if not chosen or pos in chosen]
    n = sum(r['n'] for r in selected)
    def total(key):
        return sum(r[key] for r in selected) if all(r[key] is not None for r in selected) else None

    def weighted(key):
        return (sum(r[key] * r['n'] for r in selected) / n
                if n and all(r[key] is not None for r in selected) else None)

    bb100, evbb100 = weighted('rate'), weighted('adjusted')
    summary = dict(n=n, chips=total('chips'), ev=total('ev'),
                   unresolved=sum(r['unresolved'] or 0 for r in selected), missing_numeric=sum(r['missing_numeric'] or 0 for r in selected), missing_status=sum(r['missing_status'] or 0 for r in selected), bb100=bb100, evbb100=evbb100)
    return dict(positions=list(positions.values()), stats=stats, n=n, graph=[], lines={},
                summary=summary, volume=[], trend=None,
                rates_ready=bool(n and bb100 is not None and evbb100 is not None))


def combined_profile(c,q,args,chosen):
    positions,stats={},{}
    rows=c.execute(f"""WITH picked AS MATERIALIZED (
        SELECT h.id,p.position pos,h.net,h.ev,h.bb,h.ev_status{q})
      SELECT 0,pos,count(*),
         CASE WHEN count(net)=count(*) THEN sum(net) END,
         CASE WHEN count(ev)=count(*) THEN sum(ev) END,
         CASE WHEN count(net)=count(*) AND min(coalesce(bb,0))>0 THEN 100*avg(1.0*net/bb) END,
         CASE WHEN count(ev)=count(*) AND min(coalesce(bb,0))>0 THEN 100*avg(1.0*ev/bb) END,
         sum({coverage_sql()[0]}),sum({coverage_sql()[1]}),sum({coverage_sql()[2]})
      FROM picked GROUP BY pos
      UNION ALL
      SELECT 1,x.pos,s.stat,sum(s.hits),sum(s.opps),NULL,NULL,NULL,NULL,NULL
      FROM picked x CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=x.id AND s.name='Hero'
      GROUP BY x.pos,s.stat HAVING sum(s.opps)>0""",args)
    for row in rows:
        kind,pos,a,b,d,e,f,g,m,z=tuple(row)
        if kind==0:
            positions[pos]=dict(position=pos,n=a,chips=b,ev=d,rate=e,adjusted=f,unresolved=g,missing_numeric=m,missing_status=z,facts={},counts={})
        else:
            positions[pos]['counts'][a]=[b,d]
            positions[pos]['facts'][a]=100*b/d
            if not chosen or pos in chosen:
                pair=stats.setdefault(a,[0,0]);pair[0]+=b;pair[1]+=d
    return profile_projection(positions,dict(sorted(stats.items())),chosen)



def combined_graph_rows(c, scope, args, breakdown, group_expr="p.position", group_args=(), request=0):
    """Reuse an expensive eligibility scan for positions and the ordered graph."""
    from itertools import chain

    bucket=result_case() if breakdown else "NULL"
    q=with_wtsd(scope) if breakdown else scope
    if request:
        limit = "(SELECT min(count(*)," + str(request) + ") FROM frames)" if request > 0 else "(SELECT (count(*)*"+str(-request)+"+99)/100 FROM frames)"
        ordered=f"SELECT pos,net,ev,bb,played,bucket,ev_status FROM (SELECT * FROM frames ORDER BY played DESC,id DESC LIMIT {limit}) ORDER BY played,id"
    else:
        ordered="SELECT pos,net,ev,bb,played,bucket,ev_status FROM frames ORDER BY played,id"
    cursor=c.execute(f"""WITH frames AS MATERIALIZED (
        SELECT {group_expr} pos,h.net,h.ev,h.bb,h.played,h.id,h.ev_status,{bucket} bucket{q})
      SELECT 0,pos,count(*),
         CASE WHEN count(net)=count(*) THEN sum(net) END,
         CASE WHEN count(ev)=count(*) THEN sum(ev) END,
         CASE WHEN count(net)=count(*) AND min(coalesce(bb,0))>0 THEN 100*avg(1.0*net/bb) END,
         CASE WHEN count(ev)=count(*) AND min(coalesce(bb,0))>0 THEN 100*avg(1.0*ev/bb) END,
         sum({coverage_sql()[0]}),sum({coverage_sql()[1]}),sum({coverage_sql()[2]})
      FROM frames GROUP BY pos
      UNION ALL
      SELECT 1,pos,net,ev,bb,played,bucket,ev_status,NULL,NULL
      FROM ({ordered})""",[*group_args,*args])
    positions={}
    for row in cursor:
        if row[0]==1:
            return positions,(tuple(line)[1:8] for line in chain((row,),cursor))
        pos,n,chips,ev,rate,adjusted,unresolved,missing_numeric,missing_status_count=tuple(row)[1:]
        positions[pos]=dict(position=pos,n=n,chips=chips,ev=ev,rate=rate,adjusted=adjusted,
                            unresolved=unresolved,missing_numeric=missing_numeric,missing_status=missing_status_count,facts={},counts={})
    return positions, iter(())



def replay_summaries(c, ids):
    """Ordered, bounded metadata lookup (duplicated hand IDs are valid rows)."""
    import json
    if not isinstance(ids, list) or len(ids) > 100 or any(
            not isinstance(hand, str) or not hand or len(hand)>100 for hand in ids):
        raise ValueError('Invalid replay selection page')
    rows = c.execute(
        """SELECT h.id,h.stage,p.position,p.cards,h.board,h.net,h.bb
        FROM json_each(?) j LEFT JOIN hands h ON h.id=j.value
        LEFT JOIN players p ON p.hand_id=h.id AND p.name='Hero'
        ORDER BY CAST(j.key AS INTEGER)""", (json.dumps(ids),))
    decoded=[]
    for row in rows:
        if row['id'] is None:
            decoded.append(None)
            continue
        item=dict(row)
        for key in ('cards','board'):
            item[key]=json.loads(item[key] or '[]')
        decoded.append(item)
    return dict(rows=decoded)


def explore(c, f):
    if "replay_ids" in f:
        return replay_summaries(c, f["replay_ids"])
    session_ids=None
    if f.get('sessions') is True or 'session_id' in f:
        import sessions_analytics as sessions
        gap=f.get('session_gap',30)
        if f.get('sessions') is True:
            return sessions.index(c,gap)
        group=sessions.resolve(c,f['session_id'],gap)
        if f.get('session_detail') is True:
            return sessions.detail(c,group)
        if f.get('financial') is True:
            from financial import report_rows
            return report_rows((row[2] for row in group),{})
        session_ids=sessions.ids(group)
        # Session hand requests can use their history controls; dates, buy-in
        # and the stage picker never redefine session membership.
        f={k:v for k,v in f.items() if k not in ('tournament','transitions','raw','date_from','date_to','buyin')}
    if f.get("financial") is True:
        from financial import report
        return report(c,f)
    if f.get('raw'):
        return c.execute('SELECT raw FROM hands WHERE id=?', (f['raw'],)).fetchone()[0]
    if f.get('transitions'):
        return transitions(c, f)
    if f.get('tournament'):
        query = " FROM hands h LEFT JOIN players p ON p.hand_id=h.id AND p.name='Hero' WHERE h.tournament=?"
        params=[f['tournament']]
        from blind_filter import posted_bounds
        for term,value in posted_bounds(f.get('bb_from'),f.get('bb_to')):
            query+=' AND '+term;params.append(value)
        if f.get('seats') not in ('',None):
            query+=" AND (SELECT count(*) FROM players WHERE hand_id=h.id)=?"
            params.append(int(f['seats']))
        query,params=match(query,params,f.get("research"))
        return page(c, query, params, f)
    if f.get("cbet_filter") is not None:
        register_cbet(c)
    research = f.get('research')
    batch_actions = (f.get('graph_only') is True and isinstance(research, dict)
                     and bool(research.get('pots')) and research.get('post_action') in ACTIONS)
    if batch_actions:
        try:
            c.create_function('mbr_raises_if_action', 3, raises_if_action)
        except sqlite3.OperationalError:
            # SQLite cannot replace a function with another cursor active.
            batch_actions = False
    q, args = scope(f, batch_actions=batch_actions,session_ids=session_ids)
    if "decision_windows" in f:
        from decision_trends import compare
        return compare(c, q, args, f)
    if "study_group" in f:
        from decision_trends import group_scope
        if not f.get("page"):
            raise ValueError("Comparison group requires hand history")
        q,args=group_scope(q,args,f["study_group"],f.get("stat"))
    if f.get('roster_breakdown') is True:
        if f['stage']!='final':
            raise ValueError('Final only')
        inner="SELECT h.net,h.bb,(SELECT count(*) FROM players x WHERE x.hand_id=h.id) seats"+q
        return dict(rows=[dict(r) for r in c.execute(
            "SELECT seats,COUNT(*) hands,CASE WHEN COUNT(net)=COUNT(*) THEN SUM(net) END net,"
            "CASE WHEN COUNT(net)=COUNT(*) AND MIN(coalesce(bb,0))>0 THEN 100*AVG(1.0*net/bb) END bb100 "
            "FROM ("+inner+") GROUP BY seats ORDER BY seats DESC",args)])
    chosen = list(dict.fromkeys(f.get('chosen', [])))
    part, params = q, args.copy()
    if chosen:
        part += ' AND p.position IN (' + ','.join('?' for _ in chosen) + ')'
        params.extend(chosen)
    if f.get('page') or f.get('summary_only') is True:
        return page(c, part, params, f)
    if f.get("cbet_analysis") is not None:
        return cbet_report(c,part,params,f["cbet_analysis"])
    if 'stack_report' in f:
        return stack_report(c,part,params,f['stack_report'])
    if f.get("popup_stats"):
        return frequencies(c,part,params,f)
    if f.get("popup_results") is True:
        return results(c,part,params,f)
    if f.get('profile_only') is True and not f.get('breakdown') and f.get('research') and not f.get('graph_only'):
        return combined_profile(c,q,args,chosen)
    sql = f'''SELECT p.position,count(*) AS n,
        CASE WHEN count(h.net)=count(*) THEN sum(h.net) END chips,
        CASE WHEN count(h.ev)=count(*) THEN sum(h.ev) END ev,
        CASE WHEN count(h.net)=count(*) AND min(coalesce(h.bb,0))>0 THEN 100*avg(1.0*h.net/h.bb) END rate,
        CASE WHEN count(h.ev)=count(*) AND min(coalesce(h.bb,0))>0 THEN 100*avg(1.0*h.ev/h.bb) END adjusted,
        sum({coverage_sql("h.")[0]}) unresolved,
        sum({coverage_sql("h.")[1]}) missing_numeric,sum({coverage_sql("h.")[2]}) missing_status'''
    request=f.get('graph_range',0)
    if type(request) is not int or request not in (0,-25,-50,1000,5000,10000):
        raise ValueError('Invalid graph range')
    compare=f.get('stack_compare')
    fused = (f.get('graph_only') is True and f.get('graph_range',0)==0
             and not chosen and bool(f.get('research')))
    if compare is not None:
        if f.get('graph_only') is not True:raise ValueError('Stack comparison requires a graph request')
        expr,bind=band_expr(compare)
        if compare["basis"]=="opponent":
            part,params=stack_filter_scope(part,params,{"spec":compare,"cells":[]})
        positions,frames=combined_graph_rows(c,part,params,bool(f.get('breakdown')),expr,bind,request)
        fused=True
    elif fused:
        positions, frames = combined_graph_rows(c,q,args,bool(f.get('breakdown')))
    else:
        positions = {r['position']: dict(r, facts={}, counts={}) for r in c.execute(sql + q + ' GROUP BY p.position', args)}
    stats = {}
    if f.get('graph_only') is not True:
        query = ('SELECT p.position,s.stat,sum(s.hits),sum(s.opps)' + q.replace(
            ' WHERE h.stage', f" CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=h.id AND s.name='Hero' WHERE h.stage")
            + ' GROUP BY p.position,s.stat HAVING sum(s.opps)>0 ORDER BY s.stat')
        for pos, key, hits, opps in c.execute(query, args):
            positions[pos]['counts'][key] = [hits, opps]
            positions[pos]['facts'][key] = 100 * hits / opps
            if not chosen or pos in chosen:
                pair = stats.setdefault(key, [0, 0])
                pair[0] += hits
                pair[1] += opps
    if f.get('profile_only') is True and not f.get('breakdown'):
        return profile_projection(positions, stats, chosen)
    lines = {k: [0] for k in positions if compare is not None or not chosen or k in chosen}
    selected = [positions[k] for k in lines]
    n = sum(r['n'] for r in selected)
    window=ceil(n*(-request)/100) if request<0 else min(n,request) if request else n
    step = max(1, ceil(window / 900))
    sums = dict.fromkeys(lines, 0)
    line_counts = dict.fromkeys(lines, 0)
    net = ev = actual_bb = ev_bb = window_chips = window_ev = window_unresolved = 0
    missing_ev = False
    window_missing_numeric=window_missing_status=0
    volume = {}
    graph = [[0, 0, 0]]
    trend = [[0, 0, 0]]
    split = None
    if f.get("breakdown"):
        # Use the same stored Hero denominator as WTSD. Don't decide from
        # an opponent's showdown or force absent/contradictory rows into Net.
        buckets = ("showdown", "non_showdown", "unknown")
        split = {k:[0] for k in buckets}
        split["counts"] = dict.fromkeys(buckets,0)
        totals = dict.fromkeys(buckets,0.)
        extra = ", "+result_case()
        source = with_wtsd(part)
    else:
        extra, source = ", NULL", part
    sql = 'SELECT p.position,h.net,h.ev,h.bb,h.played' + extra + ',h.ev_status,h.id AS graph_id' + source
    if window<n:
        sql='SELECT * FROM ('+sql+' ORDER BY h.played DESC,h.id DESC LIMIT ?) ORDER BY played,graph_id'
        params=[*params,window]
    else:
        sql+=' ORDER BY h.played,h.id'
    for i, row in enumerate(frames if fused else c.execute(sql, params), 1):
        pos, a, b, blind, played = tuple(row)[:5]
        unit = 1 if f.get('chips') else blind
        if not blind or blind < 0 or a is None:
            graph, lines, split = [], {}, None
            break
        day = (played or '?')[:10]
        volume[day] = volume.get(day, 0) + 1
        window_chips += a
        missing_ev |= b is None
        if b is not None: window_ev += b
        window_unresolved += int(uncovered(b,row[6]))
        window_missing_numeric += int(b is None)
        window_missing_status += int(missing_status(row[6]))
        actual_bb += a / blind
        if b is not None: ev_bb += b / blind
        net += a / unit
        if b is not None: ev += b / unit
        sums[pos] += a / unit
        line_counts[pos] += 1
        if split is not None:
            bucket = row[5]
            totals[bucket] += a / unit
            split["counts"][bucket] += 1
        if i % step == 0 or i == window:
            graph.append([i, net, ev])
            if f.get("chips"):
                trend.append([i, actual_bb, ev_bb])
            if split is not None:
                for k,v in totals.items():
                    split[k].append(v)
            for k, values in lines.items():
                values.append(sums[k])
    if missing_ev:
        graph = [[n,a,None] for n,a,b in graph]
        trend = [[n,a,None] for n,a,b in trend]
    # Missing inputs must not look like a break-even result. For a restricted
    # window, count EV coverage and chip totals from the exact visible frames.
    def recorded_total(key):
        return sum(r[key] for r in selected) if all(r[key] is not None for r in selected) else None
    summary = dict(n=window, chips=(window_chips if graph else None) if window<n else recorded_total('chips'),
                   ev=(window_ev if graph and not missing_ev else None) if window<n else recorded_total('ev'),
                   unresolved=(window_unresolved if graph else None) if window<n else sum(r['unresolved'] or 0 for r in selected),
                   missing_numeric=window_missing_numeric if window<n else sum(r['missing_numeric'] or 0 for r in selected),
                   missing_status=window_missing_status if window<n else sum(r['missing_status'] or 0 for r in selected),
                   bb100=100*actual_bb/window if window and graph else None, evbb100=100*ev_bb/window if window and graph and not missing_ev else None)
    return dict(positions=list(positions.values()), stats=stats, n=window, graph=graph, lines=lines,
                summary=summary, volume=list(volume.values())[-45:], trend=trend if f.get("chips") else None,
                **({"breakdown":split} if f.get("breakdown") else {}),
                **({"line_counts":line_counts} if f.get("compare_lines") or compare is not None else {}))


def observation(c, rows):
    from bisect import bisect_right

    first = rows[0]
    rush = [r for r in rows if r['stage'] == 'rush']
    final = [r for r in rows if r['stage'] == 'final']
    item = dict(id=first['tournament'], day=(first['played'] or '?')[:10], buyin=first['buyin'],
                rush=len(rush), history='Unverified', status='Incomplete', outcome=None, reason='Missing or conflicting data')
    # A recorded Final is evidence of participation, not evidence that every
    # summary can be pooled. Never call a rank below a confirmed surviving
    # roster a verified finish (also applies to later observed hands).
    from decimal import Decimal, InvalidOperation
    from store import saved_tournament_finish
    evidence = saved_tournament_finish(c,first['tournament']).get(first['tournament']) if final else None
    try:
        matched = bool(evidence and evidence.players==18 and evidence.started<=first['played']
                       and all(Decimal(r['buyin'].replace(',', '.'))==evidence.buyin for r in rows))
    except (InvalidOperation, AttributeError, TypeError):
        matched=False
    rosters=[r['final_roster'] for r in final if r['stack'] and r['table_size']==9
             and r['final_roster'] is not None and 2<=r['final_roster']<=9]
    conflict=matched and evidence.place>min(rosters,default=9)
    if conflict:
        item.update(reported_place=evidence.place,place_conflict=True,reason='Final roster conflicts with finish')
    if c.execute("SELECT 1 FROM partial_tournaments WHERE tournament=?", (first["tournament"],)).fetchone():
        item["reason"] = "Partial database copy"
        item["observed_final"] = bool(final)
        return item
    if not first['tournament'] or not first['buyin'] or any(not r['played'] or r['buyin'] != first['buyin'] for r in rows):
        return item
    if final:
        item['outcome'] = 'Final'
        if conflict:
            return item
        if matched:
            item['place']=evidence.place
    if rush and final and rush[-1]['played'] >= final[0]['played']:
        item['reason'] = 'Stage order ambiguous'
        return item
    if not rush or len(rush) + len(final) != len(rows):
        item['reason'] = 'Unknown stage or missing Rush'
        return item
    prefix = rush + final[:1]
    if any(not r['stack'] or r['stack'] < 0 or not r['bb'] or r['bb'] < 0 or r['net'] is None for r in prefix):
        return item
    last = prefix[-1]
    if not final and last['stack'] + last['net'] == 0:
        item.update(outcome='Bust', status='Confirmed bust', reason='Zero stack in Rush; prefix not proven')
    if any(a['played'] >= b['played'] or a['stack'] + a['net'] != b['stack']
           for a, b in zip(prefix, prefix[1:])):
        item['reason'] = 'Stack gap or tied timestamps'
        item['history'] = 'Gap or conflict'
        return item
    # A backwards blind level is conflicting evidence, independent of seat count.
    if final and any(a['level'] and b['level'] and a['level'] > b['level']
                     for a, b in zip(prefix, prefix[1:])):
        item['reason'] = 'Conflicting blind levels'
        return item
    # A consistent prefix does not establish that the tournament ended.
    if all(r['stack'] and r['stack'] > 0 and r['net'] is not None for r in rows):
        continuous = all(a['played'] < b['played'] and a['stack'] + a['net'] == b['stack']
                         for a, b in zip(rows, rows[1:]))
        ending = rows[-1]['stack'] + rows[-1]['net']
        if not continuous or ending < 0:
            item['history'] = 'Gap or conflict'
        elif ending == 0:
            item['history'] = 'Bust observed'
        else:
            item['history'] = 'End unverified'
    if not final:
        if item['outcome']:
            item.update(status='Confirmed bust', reason='Zero stack in Rush; prefix not proven')
        else:
            item['reason'] = 'No terminal hand'
        return item
    if last['stack'] + last['net'] < 0:
        item['reason'] = 'Invalid Final balance'
        return item
    if len(final) > 1 and final[1]['played'] == last['played']:
        item['reason'] = 'First Final ambiguous'
        return item
    seats = list(c.execute('SELECT seat,stack FROM players WHERE hand_id=?', (last['id'],)))
    stacks = [s for _, s in seats]
    item['observedStack'] = last['stack']
    if any(not seat or seat < 1 or seat > 9 for seat, _ in seats) or len({r[0] for r in seats}) != len(seats):
        item['reason'] = 'Invalid seats'
        return item
    if not 2 <= len(stacks) <= 9 or any(not s or s < 0 for s in stacks):
        item['reason'] = 'Invalid Final roster'
        return item
    # PokerCraft uses the nine-seat table format even for valid shorter
    # Final starts. Cross-check occupied seats against the independently
    # retained parsed participant count; a missing player row is not a
    # legitimately short table. For a legacy short row lacking its context,
    # use the *same* original hand, never a later observation.
    roster = c.execute('SELECT participants FROM final_context WHERE hand_id=?',
                       (last['id'],)).fetchone()
    if roster is not None and roster[0] != len(stacks):
        item['reason'] = 'Final roster mismatch'
        return item
    if roster is None and len(stacks) < 9:
        from core import parse
        try:
            raw = c.execute('SELECT raw FROM hands WHERE id=?', (last['id'],)).fetchone()
            hand = parse(raw[0])
            if hand.id != last['id'] or hand.stage != 'final' or sorted(
                    (p.seat, p.stack) for p in hand.players.values()) != sorted((seat, stack) for seat, stack in seats):
                raise ValueError('roster mismatch')
        except (ValueError, TypeError, KeyError, AttributeError, IndexError):
            item['reason'] = 'Unverified Final roster'
            return item
    # An independently matched finishing place cannot be worse than the
    # observed number of survivors without a contradiction in the evidence.
    if item.get('place', 0) > len(stacks):
        item.update(reported_place=item.pop('place'),place_conflict=True,reason='Final roster conflicts with finish')
        return item
    chips = last['stack']
    bb = chips / last['bb']
    item.update(status='Probable start', reason='Valid Final roster and consistent observed prefix',
                chips=chips, bb=bb, share=100*chips/sum(stacks), rank=1+sum(s > chips for s in stacks),
                bucket=bisect_right([5, 10, 15, 20, 30], bb), first=last['id'])
    return item


def metrics(items):
    from statistics import mean, median

    known = [i for i in items if i['outcome']]
    wins = sum(i['outcome'] == 'Final' for i in known)
    starts = [i for i in known if 'chips' in i]
    usable = [i for i in known if i['status'] != 'Incomplete' and i.get('history') != 'Gap or conflict']
    busts = sum(i['outcome']=='Bust' and i['status']=='Confirmed bust' for i in known)
    carried=[i['chips'] for i in starts]+[0]*busts
    finishes=[i['place'] for i in items if 'place' in i]
    m = dict(carry=mean(carried) if carried else None,carry_n=len(carried),placements_n=len(finishes), observed_finals=sum(i.get("observed_final",False) or i.get("outcome")=="Final" for i in items), partial_finals=sum(bool(i.get("observed_final")) for i in items),
             mean_place=mean(finishes) if finishes else None,
             wins_rate=100*finishes.count(1)/len(finishes) if finishes else None,
             top3_rate=100*sum(p<=3 for p in finishes)/len(finishes) if finishes else None,observed=len(items), known=len(known), finals=wins,
             rate=100*wins/len(known) if known else None,
             coverage=100*len(known)/len(items) if items else None,
             terminal=busts,
             probable=len(starts), incomplete=len(items)-len(usable),
             stackCoverage=100*len(starts)/wins if wins else None,
             rushN=len(usable), rush=mean(i['rush'] for i in usable) if usable else None)
    for key in ('chips', 'bb', 'share', 'rank'):
        values = [i[key] for i in starts]
        m[key] = mean(values) if values else None
        if key in ('chips', 'bb'):
            m['median_' + key] = median(values) if values else None
    return m


def final_stack_placements(items):
    """Report observed association; never impute a missing finish or start."""
    from bisect import bisect_right
    starts = [0]*4
    places: list[list[int]] = [[] for _ in starts]
    missing_start = 0
    for item in items:
        if item['outcome']!='Final':
            continue
        if 'bb' not in item:
            missing_start+=1
            continue
        index=bisect_right([10,20,40],item['bb'])
        starts[index]+=1
        if 'place' in item:
            places[index].append(item['place'])
    return dict(missing_start=missing_start, rows=[
        dict(group=i, starts=n, finishes=len(places[i]),
             mean=sum(places[i])/len(places[i]) if places[i] else None,
             top3=sum(x<=3 for x in places[i]) if places[i] else None)
        for i,n in enumerate(starts)])



def transitions(c, f):
    from collections import defaultdict
    from itertools import groupby

    sql = '''SELECT h.tournament,h.id,h.stage,h.played,h.buyin,h.bb,h.net,p.stack,h.level,h.table_size,fc.participants AS final_roster
             FROM hands h LEFT JOIN players p ON p.hand_id=h.id AND p.name='Hero'
             LEFT JOIN final_context fc ON fc.hand_id=h.id
             ORDER BY h.tournament,h.played,h.id'''
    summary_only=f.get("transitions_summary") is True
    days = defaultdict(list)
    items = []
    bins = [0]*6
    chip_bins = [0]*6
    from bisect import bisect_right
    from collections import Counter
    for _, group in groupby(c.execute(sql), lambda r: r['tournament']):
        rows = list(group)
        day = (rows[0]['played'] or '?')[:10]
        if ((f.get('date_from') and day < f['date_from']) or
                (f.get('date_to') and day >= f['date_to']) or
                (f.get('buyin') and rows[0]['buyin'] != limit_key(f['buyin']))):
            continue
        item = observation(c, rows)
        items.append(item)
        if summary_only:
            continue
        days[day].append(item)
        if 'bucket' in item:
            bins[item['bucket']] += 1
            item['chipBucket']=bisect_right([500,1000,1500,2000,3000],item['chips'])
            chip_bins[item['chipBucket']]+=1
    summary=dict(metrics=metrics(items), stack_places=final_stack_placements(items),
                 placements=dict(Counter(i['place'] for i in items if 'place' in i)))
    if summary_only:
        return summary
    return dict(**summary,days={day: metrics(days[day]) for day in sorted(days, reverse=True)},
                bins=bins,chip_bins=chip_bins,items=sorted(items, key=lambda i: i['day'], reverse=True))
