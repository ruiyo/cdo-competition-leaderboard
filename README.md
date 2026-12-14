# CDO Competition Leaderboard

Public GitHub Pages mirror for the Distributed Consensus Black-Box Optimization competition.

## Architecture

- **Codabench** is authoritative for submissions, task execution, scoring, and its native Overall Average Rank.
- **Private organizer pipeline** reads Codabench's native phase leaderboard, independently reconstructs its per-function fractional ranks (including the platform's missing-score penalty for incomplete submissions), verifies the native `overall_avg_rank`, downloads and validates the 28 child-task Scoring Result archives for complete submissions, and exports only sanitized summary metrics.
- **GitHub Pages** serves the static public mirror. Hidden Test task identifiers, seed values, node-level data, source hashes, and raw scoring reports remain private.

## Official ranking contract

- Each phase contains 28 function Tasks, one algorithm upload, and two fixed seeds per function.
- Each Task's Fitness is the arithmetic mean of the two fixed-seed Fitness values.
- The 28 functions have distinct leaderboard columns: `F1_mean_fitness` through `F28_mean_fitness`.
- Each seed is checked independently for function-level ranking eligibility: total disagreement D < 1e-3 and population-individual communication P/N < 1,750,000. Both seeds must pass both strict gates.
- If either seed fails, only that function's Fitness score is omitted; the other 27 function scores remain eligible. Missing scores receive Codabench's worst-rank penalty when at least one submission has a valid score in that function column.
- If every submission is invalid for a function, Codabench's native avg_rank skips that empty function column. Overall Average Rank is the mean of the active function-column fractional ranks. Lower is better. The mirror uses Codabench's native `overall_avg_rank` after independent parity verification.
- Raw Fitness values from different functions are never summed or averaged.
- Codabench remains the source of truth for its native ranking and incomplete-submission penalties. This mirror publishes only submissions whose 28 task reports have all passed organizer-side validation.

## Metrics

- **Fitness:** displayed per function; no cross-function raw-Fitness average is calculated.
- **Consensus disagreement:** per-function mean of the two seeds' total disagreement values (per-node disagreement multiplied by N), with the overall display shown as a descriptive average across 28 functions. This is distinct from the stricter 1e-8 early-stop threshold.
- **Consensus pass rate:** fraction of the two fixed-seed runs per function that stopped through the 1e-8 early-stop condition, aggregated over 56 runs. Ranking eligibility uses the separate 1e-3 threshold.
- **Communication volume:** the evaluator's `communicated_population_total`, equal to the sum of population individuals carried by successfully sent messages (P = sum over successful messages of K_m). Per-function values are averaged over the two fixed seeds; the submission total is the sum across 28 functions. Eligibility checks P/N < 1,750,000 separately for each seed.
- **FEs:** available in per-function report data for auditing, but not used as a ranking metric.

The published submission-level communication total is not divided by node count. The per-seed eligibility check is P/N. Do not substitute message-event count alone, the legacy additive `communication_cost_total` (events + population transmissions), or `communication_cost_mean` for P.

## Public data schema

The site reads only `data/leaderboard.json` (schema version 3):

- `generated_at`
- `validation.entries[]`
- `test.entries[]`

Each entry contains rank, algorithm display label, Overall Average Rank, 28/28 task-report completion status, eligible-function count, consensus rate, average total disagreement, total communication volume, and 28 sanitized per-function records. An ineligible function has no Fitness value and includes its gate-failure reason. Test records use public labels F1–F28; hidden case IDs, seeds, node counts, topology, matrices, source hashes, and raw reports are omitted.

Never publish Codabench API tokens, raw scoring archives, `scores.json`, `task_report.json`, hidden function definitions/identifiers, fixed seeds, task input files, prediction files, evaluator files, source hashes, or internal execution logs.

## GitHub Pages

1. Open Settings -> Pages in this repository.
2. Set the deployment source to GitHub Actions.
3. Push to `main` or run the Deploy leaderboard site workflow manually.
4. Site: https://ruiyo.github.io/cdo-competition-leaderboard/

## Synchronization

The organizer-side utilities are maintained in the private repository `ruiyo/cdo-competition-private`:

- `scripts/codabench_sync.py` fetches the Codabench phase leaderboard, checks native-rank parity, downloads the 28 child Scoring Result archives, and extracts private `task_report.json` files.
- `scripts/build_public_leaderboard.py` validates all 28 tasks and both fixed-seed records, combines the validated metrics with Codabench's native ranks, and writes a sanitized phase JSON.

Both utilities run only in the private organizer environment. The public Pages repository must never receive the release manifest, raw parent exports, scoring archives, or private rank references.

Codabench API retrieval, sanitized export generation, and a daily scheduled/manual synchronization workflow are implemented in the private organizer repository (`.github/workflows/sync-public-leaderboard.yml`). Activation requires the Validation and Test Phase IDs (repository variables or manual workflow inputs), `CODABENCH_API_TOKEN` and `PAGES_PUBLISH_TOKEN` (private Actions secrets), plus the current hosted-release workflow run ID. The publish token needs Contents: write on this Pages repository. Secrets must never appear in source files.

## Status

- [x] GitHub Pages frontend and Validation/Test switch
- [x] Search, per-function details, and CSV summary export
- [x] Sanitized public data schema v2
- [x] Deployment workflow
- [x] Private 28-task report validator and public-data exporter
- [x] Function-level eligibility gates: D < 1e-3 and P/N < 1,750,000 per seed
- [x] Invalid-function missing-score handling and public eligibility display
- [x] Synthetic privacy and aggregation regression tests (running in private CI)
- [ ] Historical MASOIE / CCSA-DES parent exports ingested and reconciled
- [x] Private Codabench API adapter and native-rank parity validator
- [x] Private daily/manual synchronization workflow and sanitized cross-repository publisher
- [ ] Configure Codabench token, publish token, and Validation/Test Phase IDs
- [ ] First live-data end-to-end verification
