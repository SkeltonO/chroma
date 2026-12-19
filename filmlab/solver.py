"""Levenberg-Marquardt least squares, with box bounds.

The earlier fit used Nelder-Mead on a scalar loss. That is derivative-free, and
on seven dimensions it kept parking parameters on a bound. LM works on the
residual vector instead, so it sees the shape of the error and converges in a
handful of iterations.

Bounds are handled by projection: a step that would leave the box is clamped,
and if that does not reduce the cost the damping rises instead. That is cruder
than a trust region but it is monotone in cost, which is the property that
matters — the answer never gets worse than the start.

No scipy here, on purpose. The whole point of the project is that it runs on a
clean machine.
"""

import numpy as np


def numeric_jacobian(f, x, rel_step=1e-6, floor=1e-8):
    """Central-difference Jacobian of a residual vector."""
    x = np.asarray(x, dtype=np.float64)
    f0 = np.asarray(f(x), dtype=np.float64)
    J = np.zeros((f0.size, x.size))
    for i in range(x.size):
        h = max(abs(x[i]) * rel_step, floor)
        xp = x.copy()
        xm = x.copy()
        xp[i] += h
        xm[i] -= h
        J[:, i] = (np.asarray(f(xp)) - np.asarray(f(xm))) / (2.0 * h)
    return J


def levenberg_marquardt(residual, x0, lo, hi, iters=300, tol=1e-14):
    """Minimise ||residual(x)||^2 inside [lo, hi]. Returns (x, cost, history)."""
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    x = np.clip(np.asarray(x0, dtype=np.float64), lo, hi)

    r = np.asarray(residual(x), dtype=np.float64)
    cost = float(r @ r)
    lam = 1e-2
    history = [cost]

    for _ in range(iters):
        J = numeric_jacobian(residual, x)
        A = J.T @ J
        g = J.T @ r
        diag = np.diag(A).copy()
        diag[diag <= 0] = 1e-12

        accepted = False
        for _attempt in range(10):
            try:
                step = np.linalg.solve(A + lam * np.diag(diag), -g)
            except np.linalg.LinAlgError:
                lam *= 10.0
                continue
            trial = np.clip(x + step, lo, hi)
            rt = np.asarray(residual(trial), dtype=np.float64)
            ct = float(rt @ rt)
            if ct < cost:
                gain = cost - ct
                x, r, cost = trial, rt, ct
                lam = max(lam * 0.25, 1e-12)
                accepted = True
                history.append(cost)
                if gain <= tol * max(cost, 1e-30):
                    return x, cost, history
                break
            lam *= 10.0

        if not accepted:
            break  # damping cannot rescue it; we are at a local minimum

    return x, cost, history


def multistart(residual, lo, hi, x0, starts=24, seed=0, iters=200):
    """Random starts plus the supplied guess; keeps the best."""
    rng = np.random.default_rng(seed)
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)

    best_x, best_cost = None, np.inf
    candidates = [np.clip(np.asarray(x0, dtype=np.float64), lo, hi)]
    candidates += [lo + (hi - lo) * rng.random(lo.size) for _ in range(starts)]

    for start in candidates:
        x, cost, _ = levenberg_marquardt(residual, start, lo, hi, iters=iters)
        if cost < best_cost:
            best_x, best_cost = x, cost
    return best_x, best_cost
