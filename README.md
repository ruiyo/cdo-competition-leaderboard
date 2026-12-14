# CDO Competition Leaderboard

Public GitHub Pages mirror for the Distributed Consensus Black-Box Optimization competition.

## Architecture

- **Codabench** is authoritative for submissions, task execution, scoring, and its native Overall Average Rank.
- **Private organizer pipeline** validates each root submission's 28 child-task reports, independently checks the two-seed aggregation, recomputes per-function fractional ranks, and exports only sanitized summary metrics.
- **GitHub Pages** serves the static public mirror. Hidden Test task identifiers, seed values, node-level data, source hashes, and raw scoring reports remain private.

## Official ranking contract

- Each phase contains 28 function Tasks, one algorithm upload, and two fixed seeds per function.
- Each Task's Fitness is the arithmetic mean of the two fixed-seed Fitness values.
- The 28 functions have distinct leaderboard columns: `F1_mean_fitness` through `F28_mean_fitness`.
- Each function is ranked independently in ascending Fitness order. Ties use fractional average rank.
- Overall Average Rank is the arithmetic mean of the 28 per-function fractional ranks. Lower is better.
- Raw Fitness values from different functions are never summed or averaged.
- Codabench remains the source of truth for its native ranking and incomplete-submission penalties. This mirror publishes only submissions whose 28 task reports have all passed organizer-side validation.

## Metrics

- **Fitness:** displayed per function; no cross-function raw-Fitness average is calculated.
- **Consensus disagreement:** per-function mean of the two seed-level disagreement values, with the overall display shown as a descriptive average across 28 functions.
- **Consensus pass rate:** fraction of the two fixed-seed runs per function that stopped through the verified consensus condition, aggregated over 56 runs.
- **Communication volume:** the evaluator's `communicated_population_total`, equal to the sum of population individuals carried by successfully sent messages (P = sum over successful messages of K_m). Per-function values are averaged over the two fixed seeds; the submission total is the sum across 28 functions.
- **FEs:** available in per-function report data for auditing, but not used as a ranking metric.

The communication total is not divided by the node count. Do not substitute message-event count alone, the legacy additive `communication_cost_total` (events + population transmissions), or `communication_cost_mean` for the population-individual transmission total.

## Public data schema

The site reads only `data/leaderboard.json` (schema version 2):

- `generated_at`
- `validation.entries[]`
- `test.entries[]`

Each entry contains rank, algorithm display label, Overall Average Rank, 28/28 completion status, consensus rate, average disagreement, total communication volume, and 28 sanitized per-function records. Test records use public labels F1–F28; hidden case IDs, seeds, node counts, topology, matrices, source hashes, and raw reports are omitted.

Never publish Codabench API tokens, raw scoring archives, `scores.json`, `task_report.json`, hidden function definitions/identifiers, fixed seeds, task input files, prediction files, evaluator files, source hashes, or internal execution logs.

## GitHub Pages

1. Open Settings -> Pages in this repository.
2. Set the deployment source to GitHub Actions.
3. Push to `main` or run the Deploy leaderboard site workflow manually.
4. Site: https://ruiyo.github.io/cdo-competition-leaderboard/

## Synchronization

The organizer-side export utility is maintained in the private repository `ruiyo/cdo-competition-private`:

`scripts/build_public_leaderboard.py`

It accepts the frozen release manifest and administrator-exported parent task-report folders, verifies all 28 tasks and two seed records, then writes a sanitized phase JSON. It must run only in the private organizer environment. The public Pages repository must never receive the manifest or raw parent exports.

Automated Codabench API retrieval and cross-repository publication are a separate integration step. Credentials must be stored as private GitHub Actions secrets, never in source files.

## Status

- [x] GitHub Pages frontend and Validation/Test switch
- [x] Search, per-function details, and CSV summary export
- [x] Sanitized public data schema v2
- [x] Deployment workflow
- [x] Private 28-task report validator and public-data exporter
- [x] Synthetic privacy and aggregation regression tests (running in private CI)
- [ ] Historical MASOIE / CCSA-DES parent exports ingested and reconciled
- [ ] Codabench API adapter and automatic synchronization
- [ ] Cross-repository publish credential and scheduled/triggered publication
- [ ] First live-data end-to-end verification
