"""Counterfactual model for closed fold/call decisions, with no suffix inputs."""
from math import fsum, log, sqrt
from mbr_math import icm
from night_math import MODEL, profile, resolve, roster
from night_ranges import equity


def supported(state):
    p = state["players"]
    opponents = [n for n in p if n != "Hero" and not p[n]["folded"]]
    if state["stage"] != "final":
        return "Final only"
    if (len(opponents) != 1 or p[opponents[0]]["stack"] != 0
            or not {"fold","call"} <= set(state["legal"]) or state["call"] <= 0):
        return "Requires fold/call against the sole remaining opponent already all-in"
    if not state["hole"] or not all(state["hole"]) or not all(state["board"]):
        return "Hero or the already-dealt board has unknown cards"
    return None


def money_sampling(eq, cases, mean, delta, bounds):
    """Uncertainty in estimating the *modeled mean* from sampled deals.

    Conditional on chosen ranges/rules, payouts are deterministic branch
    expectations. Bounty draw variance and incorrect assumptions are separate.
    Fold is deterministic and therefore call and call-minus-fold share one SE.
    """
    if eq["method"] == "exact":
        return dict(method="exact", stderr_usd=None, delta_ci95=None,
                    distinguishable=None)
    n = eq["iterations"]
    variance = fsum(q * (r["monetary_usd"] - mean)**2 for q, r in cases)
    stderr = sqrt(variance / (n - 1))
    # A finite-sample Hoeffding interval does not use observed extrema: an
    # unseen rare result cannot create a spuriously exact interval.
    half = (bounds[1] - bounds[0]) * sqrt(log(40) / (2 * n))
    low, high = delta-half, delta+half
    return dict(method="Hoeffding 95% (sampling only)", stderr_usd=stderr,
                delta_ci95=[low, high], distinguishable=low > 0 or high < 0)


def analyze(state, *, complete, config, ranges, seed=1, samples=6000,
            odd_clockwise=False, future=False, cancelled=lambda:False):
    if reason := supported(state):
        raise ValueError(reason)
    names, start = roster(state,complete)
    if not isinstance(ranges,list) or not 1<=len(ranges)<=2:
        raise ValueError("Provide one opponent range and optionally a sensitivity range")
    rule=profile(state["buyin_usd"],config)
    p=state["players"]
    h=names.index("Hero")
    v=next(i for i,n in enumerate(names) if i!=h and not p[n]["folded"])
    seats=[p[n]["seat"] for n in names]
    button=(sum(seat<=state["button"] for seat in seats)-1)%len(names)
    order=tuple((button+1+i)%len(names) for i in range(len(names))) if odd_clockwise is True else None
    paid=[p[n]["paid"] for n in names]
    call_paid=paid.copy()
    call_paid[h]+=state["call"]
    top,second=sorted(call_paid,reverse=True)[:2]
    pot_call=sum(call_paid)-(top-second)
    initial=icm(start,rule["buyin"],rule["payouts"]).usd[h]

    def branch(fold,score=0):
        scores=[None]*len(names)
        scores[v]=1
        if not fold:
            scores[h]=score
        out=resolve(start,paid if fold else call_paid,scores,rule,button=button,
                    odd_order=order,future=future is True)
        now=out["bounty_values"][h]
        prize=out["prize_values"][h]
        return dict(end_chips=out["stacks"][h],chip_ev=out["stacks"][h]-start[h],
                    icm_usd=prize,icm_change_usd=prize-initial,immediate_usd=now,
                    bounty_shares=out["shares"][h],monetary_usd=prize+now,
                    future_heuristic_usd=out["future_values"][h] if out["future_values"] else None)

    fold=branch(True)
    rows=[]
    def modeled_bounds(outcomes):
        # If odd-chip policy was not needed for the observed sample but could
        # matter in an unseen tie, use the conservative prize-plus-bounty bound.
        try:
            limits = [outcomes[z]["monetary_usd"] for z in range(3)]
        except KeyError:
            try:
                limits = [(outcomes[z] if z in outcomes else branch(False,z))["monetary_usd"] for z in range(3)]
            except ValueError:
                return 0.0, rule["payouts"][0]+(len(names)-1)*rule["mean"]
        return min(limits), max(limits)
    for text in ranges:
        eq=equity(state["hole"],state["board"],[text],seed=seed,samples=samples,cancelled=cancelled)
        labels = ("loss", "ties", "win")
        outcomes = {i:branch(False,i) for i,k in enumerate(labels) if eq[k]>0}
        cases = [(eq[labels[i]], result) for i,result in outcomes.items()]
        call={k:None if fold[k] is None else fsum(q*r[k] for q,r in cases) for k in fold}
        delta={k:None if fold[k] is None else call[k]-fold[k] for k in fold}
        bounds = modeled_bounds(outcomes) if eq["method"] != "exact" else None
        sampling = money_sampling(eq, cases, call["monetary_usd"], delta["monetary_usd"], bounds)
        rows.append(dict(range=text,equity=eq,fold=fold,call=call,delta=delta,sampling=sampling))
    return dict(model=MODEL,rule=rule,hero="Hero",opponent=names[v], pot_odds=state["call"]/pot_call,
                contested_after_call=pot_call,call_chips=state["call"],initial_icm_usd=initial,
                input=dict(hand=state["hand_id"],index=state["index"],action_index=state["action_index"],
                           street=state["street"],board=state["board"],hole=state["hole"], names=names,
                           start=start,paid=paid,behind=[p[n]["stack"] for n in names],complete=complete,
                           odd_clockwise=odd_clockwise,future_heuristic=future,seed=seed,samples=samples),
                models=rows)
