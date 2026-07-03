# Queuing Theory in Practice: HEYTEA's Online Ordering System

A self-directed project applying queuing theory to a real bubble tea store, comparing
the efficiency of traditional multi-line queuing against a single pooled queue fed by
an online ordering app.

## Background

Most explanations of HEYTEA's success point to branding, its membership program, or
supply chain. This project asks a narrower, more mathematical question: how much does
switching from "one line per server" to "one shared line for all servers" actually
improve customer waiting time, and why?

The two models being compared:

- **Offline (traditional):** each of the store's servers has its own queue —
  modelled as `c` independent **M/M/1** systems.
- **Online (HEYTEA's app):** all customers share one virtual queue served by
  whichever clerk is free first — modelled as a single **M/M/c** system.

Both are birth–death queuing models with Poisson arrivals and exponential service
times, differing only in whether the `c` servers pool their queue or not.

## Data

Field data was collected in person at a HEYTEA store (Foshan, Yingyue Lake
Huanyucheng branch) on 28 June 2022, with `c = 4` clerks working. Every 10 minutes,
from 12:00–13:00, two things were recorded:

1. The number of cups queued ahead, shown live in the app's ordering interface.
2. The number of completed cups placed in the pickup area.

Arrivals per interval were then backed out as `change in cups ahead + completed cups`.
The raw data is in [`data/observations.csv`](data/observations.csv).

From this, the estimated parameters are:

- `λ ≈ 15` arrivals per 10 minutes (store-wide)
- `μ ≈ 3.79` completions per 10 minutes, per server

## Method

[`analysis.py`](analysis.py) does three things:

1. **Recomputes the analytical formulas** for both models (`P0`, `P(wait)`, `Lq`,
   `Ls`, `Wq`, `Ws`) directly from the CSV, rather than hand-calculating from the
   PDF.
2. **Validates those formulas with a Monte Carlo simulation** — a discrete-event
   simulation of 200,000 customers arriving under each model, using
   next-event scheduling. Simulated mean waiting time should track the analytical
   `Wq` closely (they do, though with some spread — expected at `ρ ≈ 0.99`, where
   queue-length variance is high and long transient runs are common).
3. **Sweeps utilisation `ρ` from 0.5 to 0.99** holding `c` and `μ` fixed, and plots
   `Ls` for both models on a log scale (`figures/pooling_gain_vs_rho.png`).

## Findings

| Metric | Offline: 4×M/M/1 | Online: M/M/4 |
|---|---|---|
| Server idle probability `P0` | 0.011 | 0.001 |
| P(customer must wait) | 0.989 | 0.976 |
| Expected customers in system `Ls` (whole store) | ~360 | ~92 |
| Expected time in system `Ws` (×10 min) | ~24 | ~6 |

Pooling the queue cuts expected time in the system by roughly **4×** at this
utilisation level. That gap is not a fixed property of queuing theory — it is a
consequence of how close this particular store was running to saturation
(`ρ ≈ 0.99`). The sweep in `figures/pooling_gain_vs_rho.png` shows both models
diverge slowly at moderate utilisation (`ρ < 0.8`) but pull apart sharply as `ρ → 1`.
In other words: **pooling servers matters most exactly when a business is busiest** —
which is also when customer experience is most at stake. A store running well under
capacity would see much less benefit from switching to an online queue.

## Limitations

- Only 6 observation windows on a single day, all within the lunch peak — this
  captures a near-saturation regime well but says nothing about off-peak
  performance, where the pooling advantage is much smaller (see the sweep figure).
- Arrivals/service times are assumed Poisson/exponential by model choice, not
  verified against the data (a small sample makes formal goodness-of-fit testing
  unreliable here).
- Bread, snacks, and delivery orders share the same clerks but aren't modelled.
- `μ` is estimated as an average completion rate per server; it doesn't distinguish
  drink complexity or capture any batching efficiency clerks might get from an
  online queue's advance visibility into upcoming orders.

## Repo contents

```
├── README.md                      — this file
├── original_report.pdf            — the original 2022 written report
├── analysis.py                    — recomputation + simulation + plotting
├── data/observations.csv          — raw field observations
└── figures/pooling_gain_vs_rho.png
```

## Running it

```bash
pip install numpy matplotlib
python analysis.py
```

## Origin

This started as an independent project (2022) after studying Poisson and
exponential distributions and wanting to test queuing theory against something
observable in daily life. The original write-up is kept as `original_report.pdf` for
reference; the analysis and simulation code here were added later to make the
findings reproducible and to check the original hand-calculated results.
