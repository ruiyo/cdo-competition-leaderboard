# CDO Competition Leaderboard

Public leaderboard frontend for the Distributed Consensus Black-Box Optimization competition.

## Architecture

- Codabench remains the authority for submissions, task execution, and official scoring.
- A private GitHub Actions synchronization process reads Codabench results, associates each root submission with its 28 child tasks, validates completeness, computes aggregate rankings, and publishes sanitized data.
- GitHub Pages serves this static site. No Codabench server patching or self-hosting is required.

The site provides Validation and Test tracks, algorithm search, per-task detail expansion, CSV export, Fitness, consensus disagreement, communication metrics, and Overall Average Rank.

## Ranking and eligibility contract

- Official ranking is Fitness-based at the function/task level.
- The stop-consensus threshold is D < 1e-8, with three consecutive stable checks required for stopping.
- Ranking eligibility uses the separate final-disagreement threshold D < 1e-3.
- Communication eligibility uses P/N < 1,750,000, where P is the cumulative number of population-individual transmissions (P = sum of K_m).
- Consensus and communication are additional reported metrics; they do not replace Fitness as the official ranking score.
- A submission is not ranked until all 28 tasks have valid results.

## Privacy

Only sanitized aggregate records may be published through data/leaderboard.json. Never publish Codabench API tokens, raw scoring archives, scores.json, task_report.json, hidden Test function definitions/identifiers/seeds/topology/configuration, source hashes, private evaluator files, or internal execution logs.

## GitHub Pages

1. Open Settings -> Pages in this repository.
2. Set the deployment source to GitHub Actions.
3. Push to main or run the Deploy leaderboard site workflow manually.
4. Expected URL: https://ruiyo.github.io/cdo-competition-leaderboard/

## Private synchronization configuration

The private synchronization workflow requires CODABENCH_BASE_URL, CODABENCH_VALIDATION_PHASE_ID, CODABENCH_TEST_PHASE_ID, CODABENCH_API_TOKEN, PAGES_REPOSITORY=ruiyo/cdo-competition-leaderboard, and a narrowly scoped publish credential for this repository.

The Codabench integration reads phase leaderboard data and downloads scoring reports in batches. Keep all credentials in private GitHub Actions secrets.

## Status

- [x] Public leaderboard UI scaffold
- [x] Validation/Test track switch
- [x] Search and CSV export
- [x] Per-task detail display
- [x] GitHub Pages deployment workflow
- [ ] Codabench synchronization worker and Scoring v3 report parser
- [ ] Ranking parity and data-integrity tests
- [ ] Configure private Actions secrets and phase IDs
- [ ] First live synchronization and end-to-end verification
