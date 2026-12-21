# IEEE CEC 2027 CDO Competition

**Competition on Black-box Consensus-based Distributed Optimization (IEEE CEC 2027)**

[Validation Phase on Codabench](https://www.codabench.org/competitions/18987/) · [Validation Leaderboard](https://ruiyo.github.io/cdo-competition-leaderboard/validation/) · [Organizer Deployment Guide](SETUP_CDO_2027.md)

## Evaluation Protocol

Each algorithm submission covers 28 benchmark functions. Each function has two independent runs sharing a 12-hour limit. Each node has 3,000,000 function evaluations and up to 3,000 additional evaluations to complete the last iteration.

- **Fitness** is the global objective evaluated at the mean final solution. Lower is better.
- **System Disagreement** D is the sum of Euclidean distances from the final node solutions to their mean. Both runs must satisfy D < 0.001.
- **Communication Cost** C is the sum of message events and transmitted individuals across the system. Each run must satisfy C/N ≤ 3,000,000 for N nodes.

## Scoring and Ranking

The latest complete, compliant submission per team supplies all 28 results. On each function, order eligible entries by ascending mean fitness. Of m eligible entries, place r earns m − r + 1 points. Tied entries share the mean of their occupied ranks. Ineligible functions earn zero. The highest total score wins. Ties use eligible function count followed by first-place finishes including joint firsts. Remaining ties share rank.

Codabench provides diagnostic columns. The competition leaderboard computes cross-team scores from verified reports. Validation progress is provisional. MASOIE (C++) and CCSA-DES (Python) compete independently only in Internal Testing. They are reference baselines during official evaluation. The Hidden Test Benchmark determines the final ranking.

## Operations

The active deployment uses the Python modules in cdo2027 and the workflows cdo-2027-pages.yml and standings-watchdog.yml. Preserve the workflow filenames for external dispatch. Run the tests with `cd cdo2027 && python3 -B -m unittest -q`. Never publish competition bundles, hidden configurations, credentials, raw reports or review records.

The Validation Leaderboard reports system disagreement and communication cost separately for both runs. Its CSV retains the original column order and adds Algorithm at the end. JSON uses algorithm_name. Only explicitly public names are shown. An absent name is displayed as a dash.
