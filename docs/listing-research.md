# Listing research: Go Package Watch with n8n, Slack and Google Sheets (github)

Date: 2026-12-19
Store: github

## Search terms

- `pkg.go.dev workflow` (GitHub repository search): rank before: not found of 1 (2026-12-19; the one result is `morikuni/awgodoc`, an Alfred workflow that opens pkg.go.dev searches)
- `go package search n8n` (GitHub repository search): rank before: not found of 0 (2026-12-19)
- `pkg.go.dev scraper` (GitHub repository search): rank before: not found of 1 (2026-12-19; the one result is `igorrius/flatten-go-doc`, a CLI that flattens pkg.go.dev documentation into Markdown)
- `pkg.go.dev` (Apify Store API search): our Actor `benthepythondev/go-package-search-scraper` rank before: #2 of 3 (2026-12-19)
- `go package search` (Apify Store API search): our Actor rank before: #5 of 100 (2026-12-19)
- `go package` (Apify Store API search): our Actor rank before: #32 of 100 (2026-12-19; also `go module` #51 of 100, `golang package search` #11 of 100, `golang` not found of 12; n8n template search for `golang` and `pkg.go.dev` returned 0 workflows, and `go package` returned 9 unrelated templates such as npm install and flight packages)

## Rivals

- [pkg.go.dev Go Modules Scraper (parseforge)](https://apify.com/parseforge/go-pkg-modules-scraper): "Scrapes Go module listings from pkg.go.dev search results. Returns each module as a flat row with its import path, version, license, star count, and documentation link."; from `$19.00` per 1,000 results (`$0.021` per result on Free); 2 total users, 1 monthly user, no ratings; leads with a free-text query and `maxItems`, flat module metadata, star count and pay-per-result export, with no n8n workflow, snapshot change detection, Slack or Sheets delivery or GitHub Action.
- [Go Modules Intelligence (noniner)](https://apify.com/noniner/go-modules-intelligence): "Health and risk analysis for any Go module. Download counts, maintainer activity, issue tracking and AI risk assessment from pkg.go.dev."; from `$44.00` per 1,000 modules analyzed (`$0.10` per module analyzed per its README pricing table); 2 total users, 1 monthly user, no ratings; leads with an exact module-path array, OSV advisories, OpenSSF Scorecard, repository popularity and AI supply-chain risk text, with no keyword discovery, workflow, state, digest or Action.
- [Go Module Proxy Scraper (gio21)](https://apify.com/gio21/gomodule-proxy-scraper): "Look up Go modules on the official Go module proxy: latest version, publish time, total version count and release tags. Exact module path, no browser needed."; `$0.80` per 1,000 items (`$0.0008` per item); 1 total user, 0 monthly users, no ratings; leads with exact module-path lookup and release history, and its limits say "Only exact module paths are supported; there is no keyword or fuzzy search across the Go module ecosystem" and "README content, license, import counts and other pkg.go.dev-style documentation metadata are not returned".
- [Package Health Checker (leadharbor)](https://apify.com/leadharbor/package-registry-health): "Check packages on crates.io, Go modules, Maven Central, NuGet, Packagist and RubyGems in one schema: latest version, release age, licence, repo and yanked or deprecated flags where published."; from `$0.56` per 1,000 packages checked (`$0.0008` per checked package on Free and Bronze); 2 total users, 1 monthly user, no ratings; leads with one health schema across six registries, accepts up to 1,000 exact `ecosystem:name` entries, and has no keyword search, workflow, digest or Action.
- [awgodoc (morikuni)](https://github.com/morikuni/awgodoc): "Alfred workflow for searching pkg.go.dev."; free and open source; 2 GitHub stars; leads with a local Alfred search launcher, with no export, state, schedule, digest or GitHub Action.
- [n8n template 18872](https://n8n.io/workflows/18872): "Send Slack alerts for new npm or PyPI package releases with Apify"; free n8n template, 0 views, created 30 August 2026; leads with a 12-hour schedule using `dami_studio~package-registry-scraper`, dedupe on package name plus version and a Slack alert, covers npm and PyPI only and is not a Go package workflow for this Actor.

## Applied

- Title: `Go Package Watch with n8n, Slack and Google Sheets`
- Repository: `benthepythondev00/go-package-search-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/go-package-search-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Go Package Search Scraper Apify Actor, parse returned pkg.go.dev search rows into package, import path, synopsis, version, license, published text and imported-by count, keep a snapshot by package URL, and send new packages, version changes, updated metadata and removed packages to Slack with optional Google Sheets rows.
- Description: Leads with the concrete output (`package`, `import_path`, `synopsis`, `version`, `published`, `license`, `imported_by`, `package_url`, `source`, `scraped_at`, `search_query`, `watch_key`, `change_type`, `changed_fields`, `previous`, `first_seen`, `last_seen`), both delivery paths (n8n and GitHub Action), static-data or state-file change detection for new, version changed, updated and removed rows, local keyword, exclude, license and minimum-import filters, the 1 to 1000 `maxResults` coverage limit, dated Apify cost facts, pkg.go.dev terms and robots.txt limits, and an FAQ answering setup, cost, filters, standard library rows, capped runs, API keys and MCP use.
- Why: No importable n8n workflow or GitHub Action exists for Go package search on pkg.go.dev. GitHub repository search for `go package search n8n` returned 0 results on 19 December 2026, `pkg.go.dev workflow` returned `morikuni/awgodoc` (an Alfred launcher), and `pkg.go.dev scraper` returned `igorrius/flatten-go-doc` (a Markdown flattener). n8n template search for `golang` and `pkg.go.dev` returned 0 workflows, and `go package` returned 9 unrelated templates. The closest Apify Go Actors return data only; none ships a schedule-ready new-package and version-change workflow with Slack and Sheets delivery. Our package wraps `benthepythondev/go-package-search-scraper` at `$0.00005` start plus `$0.0015` per saved row on Free (Store from `$1.20` per 1,000 results) and adds deterministic package and version alerts.

## Feature baseline

- Free-text pkg.go.dev search without a login or API key: baseline (2 of 6 rivals: parseforge/go-pkg-modules-scraper accepts free-text query; morikuni/awgodoc searches pkg.go.dev from Alfred); ours: yes, tested by `test_http_body_expression`, `test_runner_build_input` and the live Actor run on 19 December 2026
- Structured package fields (package or module name, version, license and URL): baseline (4 of 6 rivals: parseforge, noniner, leadharbor and n8n template 18872; gio21 omits license and import counts; awgodoc displays the page instead of exporting rows); ours: yes for package, import path, synopsis, version, license, published text, imported_by and package URL, tested by `test_runner_parse_and_change_detection` and `test_committed_real_run_and_snapshot`
- Result cap per run: baseline (6 of 6 rivals cap results through `maxItems`, `maxResults`, package lists or a fixed preview); ours: yes for `maxResults` 1 to 1000, tested by `test_runner_build_input`, `test_http_body_expression` and the Code node harness
- Scheduled or repeatable re-runs: baseline (5 of 6 rivals: the Apify Actors support schedules and template 18872 runs every 12 hours; awgodoc is manual); ours: yes, tested by `test_workflow_shape` (n8n Schedule Trigger) and the Action cron example in README
- JSON or CSV style export: baseline (5 of 6 rivals: the Apify Actors export dataset items; template 18872 posts Slack; awgodoc opens the site); ours: yes for JSON rows from the GitHub Action and n8n Google Sheets append, tested by `test_cli_against_mock_apify_endpoint`
- No external database or LLM provider key: baseline (5 of 6 rivals: the Apify Actors rely on Apify datasets and schedules; awgodoc is local); ours: yes, snapshot in n8n workflow static data or a JSON state file, checked by `test_notes_and_no_embedded_credentials` and `test_no_prohibited_links_or_credentials`
- Slack digest: baseline (1 of 6 rivals: template 18872 posts Slack alerts; the five Go Actors return rows only); ours: yes, configured in the workflow JSON and digest format tested by the Code node harness and `test_runner_parse_and_change_detection`
- Google Sheets append: differentiator (0 of 6 rivals); ours: yes, configured on **Append to Google Sheets** and checked by `test_workflow_shape` and `test_docs_and_metadata`
- Version change detection across runs: differentiator (0 of 5 Go rivals; template 18872 dedupes package name plus version for npm and PyPI only); ours: yes for unseen packages, changed versions and other tracked metadata edits, tested by the Code node harness and `test_runner_parse_and_change_detection`
- Importable n8n workflow JSON for this Actor: differentiator (0 of 6 rivals; template 18872 wraps a different npm/PyPI Actor); ours: yes, tested by `test_workflow_shape`, `test_http_node_maps_inputs_to_actor`, `test_set_node_matches_defaults` and `test_code_node_harness`
- GitHub Action with JSON state file and release: differentiator (0 of 6 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint` and published as tag `v1.0.0`
- Local keyword, exclude, license and minimum-import filters: differentiator (0 of 6 rivals document post-fetch filters; parseforge searches at source and leadharbor accepts exact package names); ours: yes for `keywordFilter`, `excludeKeyword`, `licenseFilter` and `minImports`, tested by the harness and `test_runner_parse_and_change_detection`
- pkg.go.dev metadata parsing into version, license, published text and imported-by count: differentiator (0 of 6 rivals parse the pkg.go.dev `Imported by` count; parseforge returns a star count and separate version and license fields from its own parser); ours: yes, tested by the harness, `test_runner_parse_and_change_detection` and the standard library `net/http` case
- Standard library rows such as net/http: differentiator (0 of 6 rivals document Go standard library handling; our Actor returns `http (net/http)` with `go1.27.5` metadata); ours: yes, parsed to `http`, `net/http`, `go1.27.5`, `BSD-3-Clause`, tested by the Code node harness and `test_runner_parse_and_change_detection`
- Coverage beyond the first 1,000 search rows or by exact module path list: 4 of 6 rivals (gio21 takes exact module paths, noniner takes a module array, leadharbor checks up to 1,000 names, parseforge offers a larger paid `maxItems`); ours: missing (the Actor returns only the pkg.go.dev search slice up to `maxResults`, maximum 1,000, with no offset or page input; README and FAQ state the gap)

## AI search (GEO/AEO)

- "Is there an n8n workflow for Go package search on pkg.go.dev?": answered by the README intro, README "What is in this repository" and `workflows/go-package-search-watch.json`.
- "How do I get alerts when a Go package version changes on pkg.go.dev?": answered by README "How the change detection works" and FAQ "How do I get alerts when a Go package version changes on pkg.go.dev?".
- "Can I run the Go Package Search Scraper from GitHub Actions?": answered by README "GitHub Action" and `action.yml`.
- "How much does a Go Package Search Scraper run cost on Apify?": answered by README "Cost" and FAQ "How much does a Go Package Search Scraper run cost?" with dated Free-plan event prices.
- "Can I filter Go packages by license, keyword or minimum imports?": answered by README "Watch settings" and FAQ "Can I filter by license, keyword or minimum imports?".
- "Does the Go Package Search Scraper need a pkg.go.dev login or API key?": answered by README FAQ "Does it need a pkg.go.dev account or API key?" and "Data source, licence and limits".
- "Does the workflow report removed packages when a run is capped?": answered by README "Coverage and scope" and FAQ "Does it report removed packages when a run is capped?".

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
