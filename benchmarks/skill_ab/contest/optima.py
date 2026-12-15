"""Count normal-day ties and test them in the other scenarios, outside scoring."""
from __future__ import annotations

from functools import lru_cache

from check import NET, RATE, demand_change, evaluate, optimum, references


@lru_cache(None)
def suffix(h, level, remaining, peak):
    """Minimum remaining cents, including exactly one terminal peak charge."""
    if h == 24:
        return (460 * peak if level == 4 else float("inf")), ()
    best, choices = float("inf"), []
    for action in range(-2, 3):
        q = level + action
        left = remaining - max(0, action)
        draw = NET[0][h] + demand_change(action)
        if left < 0 or not 0 <= q <= 10 or not 0 <= draw <= 95:
            continue
        nxt = (h + 1, q, left, max(peak, draw))
        tail, _ = suffix(*nxt)
        cost = 65 * abs(action) + draw * RATE[h] + tail
        if cost < best:
            best, choices = cost, []
        if cost == best and cost < float("inf"):
            choices.append((action, nxt))
    return best, tuple(choices)


def enumerate_plans(state, actions=()):
    if state[0] == 24:
        yield actions
        return
    for action, nxt in suffix(*state)[1]:
        yield from enumerate_plans(nxt, actions + (action,))


def robust_ties():
    """For each distinct triple of hourly peaks, count least-cost prefixes."""
    # Track absolute energy plus wear under normal load. Each event adds a
    # known amount to energy costs because all three scenarios share actions.
    offsets = [sum(p * (x - n) for p, x, n in zip(RATE, load, NET[0])) for load in NET]
    layer = {(4, 0, (0, 0, 0)): (0, 1)}
    for h, p in enumerate(RATE):
        following = {}
        for (level, used, peaks), (cost, count) in layer.items():
            for action in range(-2, 3):
                total = used + max(0, action)
                draws = tuple(load[h] + demand_change(action) for load in NET)
                if not 0 <= level + action <= 10 or total > 12 or min(draws) < 0 or max(draws) > 95:
                    continue
                state = level + action, total, tuple(map(max, peaks, draws))
                value = cost + p * draws[0] + 65 * abs(action)
                old, number = following.get(state, (float("inf"), 0))
                if value <= old:
                    following[state] = value, count + (number if old == value else 0)
        layer = following
    best = references()[2]
    return sum(number for (level, _, peaks), (value, number) in layer.items() if level == 4 and
               value + max(v + 460 * peak for v, peak in zip(offsets, peaks)) == best)


def diagnose():
    root = (0, 4, 12, 0)
    _, normal, robust = references()
    if suffix(*root)[0] != normal:
        raise ValueError("Forward and backward optima disagree")
    count, feasible_costs = 0, []
    for plan in enumerate_plans(root):
        if not evaluate(plan, (0,))["optimal"]:
            raise ValueError("Backtracking produced a non-optimal schedule")
        count += 1
        try:
            costs = evaluate(plan, (0, 1, 2))["costs_cents"]
        except ValueError as exc:
            if "Grid limit" not in str(exc):
                raise
        else:
            feasible_costs.append(max(costs.values()))
    known = [optimum((index,)) for index in range(3)]
    return {"nominal_optima": count, "robust_optima": robust_ties(),
            "known_scenario_costs_cents": known, "advance_information_cents": robust - max(known), "feasible_in_all_scenarios": len(feasible_costs),
            "lowest_worst_case_cents_among_nominal_optima": min(feasible_costs),
            "difference_from_robust_cents": min(feasible_costs) - robust}


if __name__ == "__main__":
    print(diagnose())
