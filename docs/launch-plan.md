# Launch week: Go Package Watch with n8n, Slack and Google Sheets (github)

Date: 2026-12-19

## Day 1

- Engine job publishes `benthepythondev00/go-package-search-scraper-n8n-workflow`, pushes the verified bundle, creates the `v1.0.0` release for the GitHub Action, reads back the raw README, workflow JSON, runner, `action.yml`, `llms.txt` and docs, and records the verified public URL through the job-scoped `record_route` callback.
- Engine job sets repository topics: `n8n`, `n8n-workflow`, `golang`, `go`, `pkg-go-dev`, `apify`, `github-actions`, `workflow-automation`, `dependency-monitoring`, `slack`, `google-sheets`, `developer-tools`.

## Day 2-3

- Engine job reads GitHub repository traffic (views, clones), stars, forks and release downloads for `go-package-search-scraper-n8n-workflow`.
- Draft for Ben only: one short factual reply in an n8n community or Go tooling thread where someone asks for Go package release alerts, a pkg.go.dev monitor or an Apify to n8n package watch, disclosing authorship and linking the repository. No unsolicited posts and no n8n template submission, since n8n template submissions are skipped per Ben 2026-10-06.
- Engine job watches Apify Actor runs for `go-package-search-scraper` and refreshes the real-run example and README run date after later successful runs with `X-IE-Probe: 1`.

## Day 4-7

- Engine job compares the Apify Actor run count for `go-package-search-scraper` with the day 1 baseline (141 total runs, 2 total users and 1 monthly user on 2026-12-19 after the live example and default-query probe runs) to check for referral runs.
- Engine job refreshes `data/actor.json` if Apify pricing or metadata drifts.
- Engine job answers any GitHub issue with setup problems and fixes the workflow JSON or runner if a real import error is reported.
- If referral runs appear, draft a follow-up proposal to add structured version, license, published date and imported-by fields to the Actor output so consumers do not rely on parsing the search snippet text.

## Measure

- GitHub repository views: at least 50 by day 7
- GitHub clones and release downloads: at least 10 by day 7
- New Apify runs for `go-package-search-scraper`: at least 1 attributable to the repository by day 7
- Workflow import or CLI failures reported: 0 unresolved by day 7
