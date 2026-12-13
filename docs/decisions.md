# Decision Log

| # | Date | Decision | Reason |
|---|------|----------|--------|
| D1 | 2026-12-05 | Python 3.12 in conda env `gridwise`; packages via pip only | Stable arm64 wheels; requirements.txt stays the single source of truth for deployment |
| D2 | 2026-12-05 | Always use `python -m pip` | Plain `pip` resolved to a separate Python 3.10 install |
| D3 | 2026-12-05 | PuLP 4.x with CBC via `pulp[cbc]` extra; PuLP 3.x API not used | PuLP 4 removed the bundled CBC and changed the modelling API |
| D4 | 2026-12-05 | Node 24 LTS (Homebrew node@24) | Node 20 is end-of-life |
| D5 | 2026-12-05 | Requirements spec v0.2 frozen | Phase 0 complete |
| D6 | 2026-12-05 | Next 16 + React 19 + R3F 9 + Drei 10 + motion; app/ at frontend root | Verified compatible via npm ls; R3F smoke test renders |
| D7 | 2026-12-09 | Conformal scores on the log scale, |ln(y/ŷ)|, instead of spec A7's absolute |y − ŷ| | Same guarantee; absolute intervals were 3.6 h wide for 1 h shoppers and covered commuters only 78.5 % (coverage_sweep) |
| D8 | 2026-12-09 | Energy-first LP weights by default (early 0.05, peak 0.1); spec weights kept as PEAK_AWARE_WEIGHTS | Peak shaving spreads charging toward deadlines and roughly doubled unmet energy under early departures (15-draw pilot, sigma 0.3); trade-off to be swept in Phase 6 |
| D9 | 2026-12-09 | Pin the LP solver per experiment (CBC) and record it in every results row | LP optima are not unique; CBC and HiGHS chose different equal-cost schedules, giving slightly different pilot results |
| D10 | 2026-12-13 | Plan C: freeze `LP-U+u2.0` (urgency term k/tau_i), chosen on seeds 0-29 at sigma 0.2 | Tuned before test data were seen; evaluated once on seeds 1000-1099 |
| D11 | 2026-12-13 | Live demo defaults to `LP-U+u2.0`; API replays one real, recorded engine run per request | Best LP on held-out data (D10); replay keeps the stream deterministic and every number traceable to the engine |
