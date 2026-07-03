"""
HEYTEA Queuing Theory — analysis and simulation.

Recomputes the analytical M/M/1 (x c parallel queues) vs M/M/c results from the
original field observation, then validates them with a discrete-event Monte Carlo
simulation, and produces a figure showing why the online (pooled) system's
advantage grows sharply as utilisation rho approaches 1.

Run: python analysis.py
"""
import csv
import math
import random
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
DATA = HERE / "data" / "observations.csv"
FIGDIR = HERE / "figures"
FIGDIR.mkdir(exist_ok=True)

C = 4  # number of servers/clerks observed in store


# ---------------------------------------------------------------------------
# 1. Recompute parameters from the raw field data
# ---------------------------------------------------------------------------
def load_data():
    arrivals, completed = [], []
    with open(DATA, newline="") as f:
        for row in csv.DictReader(f):
            arrivals.append(int(row["arrivals_in_period"]))
            completed.append(int(row["completed_cups_in_period"]))
    return arrivals, completed


def estimate_params(arrivals, completed, c=C):
    n_periods = len(arrivals)
    lam = sum(arrivals) / n_periods          # mean arrivals per 10-min period
    mu = sum(completed) / (c * n_periods)    # mean service completions per server per period
    return lam, mu


# ---------------------------------------------------------------------------
# 2. Analytical formulas
# ---------------------------------------------------------------------------
def mm1_metrics(lam_sub, mu):
    """Single M/M/1 subsystem (one of c parallel queues)."""
    rho = lam_sub / mu
    if rho >= 1:
        return dict(rho=rho, P0=float("nan"), Ls=float("inf"), Ws=float("inf"))
    P0 = 1 - rho
    Ls = rho / (1 - rho)
    Ws = Ls / lam_sub
    return dict(rho=rho, P0=P0, Ls=Ls, Ws=Ws)


def mmc_metrics(lam, mu, c):
    """Pooled M/M/c system."""
    a = lam / mu  # offered load
    rho = a / c
    if rho >= 1:
        return dict(rho=rho, P0=float("nan"), Pwait=float("nan"), Ls=float("inf"), Ws=float("inf"))
    sum_terms = sum(a**k / math.factorial(k) for k in range(c))
    tail_term = (a**c / math.factorial(c)) * (1 / (1 - rho))
    P0 = 1 / (sum_terms + tail_term)
    Pwait = tail_term * P0  # P(N >= c), Erlang-C
    Lq = Pwait * rho / (1 - rho)
    Ls = Lq + a
    Ws = Ls / lam
    Wq = Lq / lam
    return dict(rho=rho, P0=P0, Pwait=Pwait, Lq=Lq, Ls=Ls, Ws=Ws, Wq=Wq)


# ---------------------------------------------------------------------------
# 3. Monte Carlo discrete-event simulation (validates the formulas above)
# ---------------------------------------------------------------------------
def simulate_mmc(lam, mu, c, n_customers=200_000, seed=0):
    """Simulate a pooled M/M/c queue via next-event scheduling."""
    rng = random.Random(seed)
    server_free_at = [0.0] * c
    t = 0.0
    total_wait = 0.0
    total_system_time = 0.0
    queue_len_area = 0.0  # time-integral of number in queue, for Lq via Little's law check
    last_event_time = 0.0

    for _ in range(n_customers):
        t += rng.expovariate(lam)
        # pick the server that frees up earliest
        idx = min(range(c), key=lambda i: server_free_at[i])
        start_service = max(t, server_free_at[idx])
        wait = start_service - t
        service_time = rng.expovariate(mu)
        server_free_at[idx] = start_service + service_time
        total_wait += wait
        total_system_time += wait + service_time

    return dict(
        mean_wait=total_wait / n_customers,
        mean_system_time=total_system_time / n_customers,
    )


def simulate_mm1(lam_sub, mu, n_customers=200_000, seed=0):
    return simulate_mmc(lam_sub, mu, c=1, n_customers=n_customers, seed=seed)


# ---------------------------------------------------------------------------
# 4. Run everything
# ---------------------------------------------------------------------------
def main():
    arrivals, completed = load_data()
    lam, mu = estimate_params(arrivals, completed, C)
    lam_sub = lam / C

    print(f"Estimated lambda (arrivals / 10 min, whole store): {lam:.3f}")
    print(f"Estimated mu (service completions / 10 min / server): {mu:.3f}")
    print()

    offline = mm1_metrics(lam_sub, mu)
    online = mmc_metrics(lam, mu, C)

    print("=== Analytical results ===")
    print(f"Offline c*M/M/1 : rho={offline['rho']:.3f}  Ls(per queue)={offline['Ls']:.2f}  "
          f"Ls(whole store)={offline['Ls']*C:.2f}  Ws={offline['Ws']:.2f} (x10min)")
    print(f"Online  M/M/c   : rho={online['rho']:.3f}  Ls={online['Ls']:.2f}  "
          f"P(wait)={online['Pwait']:.3f}  Ws={online['Ws']:.2f} (x10min)")
    print()

    print("=== Monte Carlo simulation (validation, 200,000 customers) ===")
    sim_offline = simulate_mm1(lam_sub, mu)
    sim_online = simulate_mmc(lam, mu, C)
    print(f"Offline sim mean wait: {sim_offline['mean_wait']:.2f}  "
          f"(analytical Wq = {offline['Ws'] - 1/mu:.2f})")
    print(f"Online  sim mean wait: {sim_online['mean_wait']:.2f}  "
          f"(analytical Wq = {online['Wq']:.2f})")
    print()
    print("Simulation and analytical Wq should be close, confirming the formulas are")
    print("applied correctly and the huge offline/online gap is a real consequence of")
    print("running close to saturation (rho ~ 0.99), not an arithmetic artifact.")

    # -----------------------------------------------------------------
    # Insight figure: why does pooling help so much here?
    # Sweep rho and compare Ls for offline (c independent M/M/1) vs pooled M/M/c
    # holding c fixed, to show the gap widens sharply as rho -> 1.
    # -----------------------------------------------------------------
    rhos = np.linspace(0.5, 0.99, 200)
    Ls_offline = []
    Ls_online = []
    for r in rhos:
        # back out lambda for this rho, holding mu fixed
        lam_sweep = r * C * mu
        off = mm1_metrics(lam_sweep / C, mu)
        on = mmc_metrics(lam_sweep, mu, C)
        Ls_offline.append(off["Ls"] * C)
        Ls_online.append(on["Ls"])

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(rhos, Ls_offline, label="Offline: 4 x M/M/1 (separate queues)", color="#c0392b")
    ax.plot(rhos, Ls_online, label="Online: pooled M/M/4", color="#2471a3")
    ax.axvline(offline["rho"], color="gray", linestyle="--", linewidth=1,
               label=f"Observed rho ~ {offline['rho']:.2f}")
    ax.set_yscale("log")
    ax.set_xlabel("Utilisation rho (= lambda / (c*mu))")
    ax.set_ylabel("Expected customers in system, Ls (log scale)")
    ax.set_title("Pooling gains explode as the system approaches saturation")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGDIR / "pooling_gain_vs_rho.png", dpi=150)
    print(f"\nSaved figure: {FIGDIR / 'pooling_gain_vs_rho.png'}")


if __name__ == "__main__":
    main()
