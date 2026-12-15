"""Optional independent SciPy MILP check of both exact objectives, in cents."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from check import HOURS, NET, RATE, evaluate, optimum


def solve(scenarios):
    # Each hour has one active choice among five actions. Scenario costs
    # are bounded above by a common worst-case bill z. No DP states are used.
    k = len(scenarios)
    n = 24 * 5 + k + 1
    eye = np.eye(n)
    pick = eye[:120].reshape(24, 5, n)
    peaks = eye[120:120+k]
    z = eye[-1]
    charging = np.array([0, 0, 0, 1, 2]) @ pick
    discharging = np.array([2, 1, 0, 0, 0]) @ pick
    inventory = np.cumsum(charging - discharging, axis=0)
    purchased = 10 * charging - 8 * discharging
    marginal = (np.array(RATE) @ purchased) + 65 * (charging + discharging).sum(axis=0)
    constraints = [
        LinearConstraint(pick.sum(axis=1), 1, 1),
        LinearConstraint(inventory, -4, 6),
        LinearConstraint(inventory[-1], 0, 0),
        LinearConstraint(charging.sum(axis=0), 0, 12),
    ]
    for j, scenario in enumerate(scenarios):
        fixed = np.array(NET[scenario])
        constraints += [
            LinearConstraint(purchased, -fixed, 95 - fixed),
            LinearConstraint(peaks[j] - purchased, fixed, np.inf),
            LinearConstraint(z - 460 * peaks[j] - marginal, RATE @ fixed, np.inf),
        ]
    solved = milp(c=z, integrality=np.r_[np.ones(120), np.zeros(k+1)],
                  bounds=Bounds(0, np.r_[np.ones(120), np.full(k, 95), np.inf]),
                  constraints=constraints, options={"mip_rel_gap": 0})
    if not solved.success:
        raise RuntimeError(solved.message)
    q = [int(np.argmax(pick[h] @ solved.x)) - 2 for h in HOURS]
    if abs(solved.fun - optimum(scenarios)) > 1e-5 or not evaluate(q, scenarios)["optimal"]:
        raise ValueError(f"Independent solver mismatch for {scenarios}")
    print(scenarios, "MILP = DP =", round(solved.fun), "cents")


if __name__ == "__main__":
    solve((0,))
    solve((0, 1, 2))
