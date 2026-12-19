# Go Package Watch with n8n, Slack and Google Sheets

This repository contains an importable **n8n workflow** and a matching **GitHub Action** that run the [Go Package Search Scraper](https://apify.com/benthepythondev/go-package-search-scraper) Apify Actor on a schedule. Each run cleans the returned pkg.go.dev search results, parses package name, import path, synopsis, version, license, published text and imported-by count, compares them with the previous snapshot, reports new packages, version changes, updated metadata and removed packages, and sends a digest to Slack with optional Google Sheets rows. It is built for Go developers, platform and DevSecOps teams, dependency researchers, software catalogue owners and developer-tooling teams that track pkg.go.dev packages.

The workflow needs one Apify API token and n8n workflow static data. It needs no database, LLM key or separate scraping code. pkg.go.dev itself needs no login or API key.

## Coverage and scope

Read this before you size the watch. The Apify Actor accepts two inputs: `query` (free text or an exact module path, default `http`) and `maxResults` (1 to 1000, default `3`). It reads the public pkg.go.dev search page and returns the matching rows as flat records. On 19 December 2026 a live run with `{"query":"jwt","maxResults":10}` returned 10 rows, and the rows are saved in `examples/real-run.json`.

The Actor returns only the first `maxResults` rows of the pkg.go.dev search response for the query. It has no offset, page or module-path list input. Set `maxResults` to 1000 for the widest slice the Actor allows. Local keyword, exclude, license and minimum-import filters run on the rows the Actor returns, so they narrow the slice rather than searching pkg.go.dev themselves. The workflow reports `removed` only on a complete run, which means a run that returned more than 0 rows and fewer rows than `maxResults`. At the 1,000 cap, or whenever the returned count equals `maxResults`, missing packages are not reported as removed.

The Actor raises an error instead of returning an empty dataset when pkg.go.dev has no matching records. In n8n a failed Actor call stops the workflow with the HTTP error; in the GitHub Action the runner exits with code 1 and prints the error.

## What is in this repository

- `workflows/go-package-search-watch.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, pkg.go.dev metadata parsing, snapshot change detection, a Slack digest and Google Sheets append.
- `action.yml` and `scripts/run_go_package_search_watch.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, write a JSON array of changed package rows plus a plain-text digest, and keep state in an optional JSON file.
- `examples/real-run.json`: ten real package rows from a live Actor run on 19 December 2026 (`query: jwt`, `maxResults: 10`), including `github.com/golang-jwt/jwt/v5` at `v5.4.0` and `github.com/auth0/go-jwt-middleware/v2` with a relative `3 days ago` publish label.
- `examples/input-real-run.json`: the input used for the live run (`{"query": "jwt", "maxResults": 10}`).
- `data/actor.json`: snapshot of the public Apify Store metadata and pricing events.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never put a token in the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/go-package-search-watch.json`.
3. Open **Set watch settings** and edit the values. The defaults search pkg.go.dev for `http`, request 25 rows, apply no local filter and use the placeholder Slack webhook.
4. Select your Header Auth credential on **Run Go Package Search Scraper**.
5. Replace the Slack webhook URL in **Set watch settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to seed the snapshot, then activate **Daily schedule**. The first run reports every returned package as new. Later runs report only new packages, version changes, updated metadata and packages missing from a complete result.

If the Actor returns no matching rows, or every returned package matches the stored snapshot, the Code node returns no items and the Slack and Sheets nodes are skipped.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `query` | `http` | pkg.go.dev search text or an exact module path, such as `jwt` or `github.com/golang-jwt/jwt/v5`. Up to 200 characters. |
| `maxResults` | `25` | Number of pkg.go.dev search rows requested from the Actor (1 to 1000). |
| `keywordFilter` | empty | Comma-separated local include filter matched against package, import path, synopsis, license, version and the query. Case-insensitive. |
| `excludeKeyword` | empty | Comma-separated local exclude filter matched against the same fields. Case-insensitive. |
| `licenseFilter` | empty | Comma-separated license names or fragments, such as `MIT, Apache-2.0, BSD`. A row matches when its parsed license contains any token. Case-insensitive. |
| `minImports` | `0` | Minimum `Imported by` count parsed from pkg.go.dev metadata. `0` disables the filter; rows without an imported-by count are dropped when the setting is above `0`. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The HTTP Request node sends the Actor input schema fields `query` and `maxResults` as `{"query":"http","maxResults":25}` with the defaults. Keyword, exclude, license and minimum-import filters run locally in the Code node after the Actor returns rows, so rows skipped by a local filter are still billed by Apify.

## Output fields

Each changed package becomes one row with these fields:

| Field | Example from the live run |
|---|---|
| `package` | `jwt` |
| `import_path` | `github.com/golang-jwt/jwt/v5` |
| `synopsis` | `Package jwt is a Go implementation of JSON Web Tokens: ...` or empty |
| `version` | `v5.4.0`, `v4.0.0-preview1` or `go1.27.5` |
| `published` | `Nov 30, 2026` or `3 days ago` |
| `license` | `MIT`, `BSD-3-Clause` or `Apache-2.0` |
| `imported_by` | `18004` or `null` |
| `package_url` | `https://pkg.go.dev/github.com/golang-jwt/jwt/v5` |
| `source` | `pkg.go.dev` |
| `scraped_at` | ISO timestamp of the workflow run |
| `search_query` | `jwt` |
| `watch_key` | Snapshot scope for the run |
| `change_type` | `new`, `version_changed`, `updated` or `removed` |
| `changed_fields` | Comma-separated tracked fields that changed, empty for new and removed rows |
| `previous` | Previous values for changed fields |
| `first_seen` | First run timestamp of the package in this scope |
| `last_seen` | Latest run timestamp that saw the package |

The Actor returns `package` as the package name followed by the import path in parentheses, for example `jwt (github.com/golang-jwt/jwt/v5)`, and `metadata` as a readable string such as `Imported by 18,004 | v5.4.0 published on Nov 30, 2026 | MIT`. The workflow splits those into the fields above. Standard library rows parse as `http`, `net/http` and `go1.27.5`. If pkg.go.dev changes the metadata format, version, license, published text and imported-by count stay empty while the package name, import path, synopsis and URL remain populated.

## How the change detection works

The Code node keeps a snapshot of every package it has seen in n8n workflow static data under `goPackageSearchSeen`, keyed by watch scope and by package URL. The GitHub Action runner stores the same structure in a JSON file under `scopes`.

- **new:** the package URL is not in the current watch scope. The first run reports every returned package as new.
- **version_changed:** the parsed version changed. This wins over an update on the same run.
- **updated:** package, import path, synopsis or license changed without a version change.
- **removed:** the package URL was in the previous snapshot and is missing from a complete current result. Removed rows leave the snapshot.

Tracked fields are package, import path, synopsis, version and license. Published text and imported-by counts are stored and shown in the digest, but they do not trigger alerts by themselves: relative publish labels such as `3 days ago` shift daily, and import counts move often.

The watch scope is built from the query, result cap and filters, so changing the query, cap or any filter starts a separate snapshot. The first run for a new scope reports every returned package as new.

If the Actor returns no matching rows, or every returned package matches the stored snapshot, the workflow returns no items.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Go package watch

on:
  schedule:
    - cron: "0 7 * * *"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  go-packages:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: benthepythondev00/go-package-search-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          query: "jwt"
          max_results: "25"
          keyword_filter: "jwt"
          license_filter: "MIT, Apache-2.0, BSD"
          min_imports: "100"
          state_file: "go-package-search-state.json"
          output_path: "go-package-search.json"
          digest_path: "go-package-search-digest.txt"
      - run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add go-package-search-state.json
          git commit -m "chore: update Go package watch snapshot" || true
          git push
```

The Action writes the JSON array to `output_path` and the digest to `digest_path`, and exposes outputs `count`, `new_count`, `version_changed_count`, `updated_count`, `removed_count`, `digest`, `output_path`, `digest_path` and `watch_key`. Keep the `state_file` between runs with a commit, cache or artifact so later runs report only changes. Without a persisted state file every run behaves like the first run and reports every package as new.

The runner also works as a command-line tool with Python 3.9 or newer:

```bash
export APIFY_TOKEN=your_apify_token
python3 scripts/run_go_package_search_watch.py \
  --query jwt \
  --max-results 25 \
  --keyword-filter "jwt" \
  --exclude-keyword "fiber" \
  --license-filter "MIT, BSD" \
  --min-imports 100 \
  --state-file go-package-search-state.json \
  --output go-package-search.json \
  --digest-output go-package-search-digest.txt
```

Use `--dry-run` to print the Actor input, watch key and filters without making a request. The runner writes the digest to stdout and to `--digest-output`, each digest ending with `Powered by https://apify.com/benthepythondev/go-package-search-scraper`.

## Cost

On 19 December 2026 the Actor Store page listed the price from `$1.20` per 1,000 results, and the Apify Free plan pricing record charged `$0.00005` per run start plus `$0.0015` for each saved pkg.go.dev row. Higher Apify plans receive Store discounts: the result event was `$0.00135` on Bronze, `$0.001275` on Silver, `$0.0012` on Gold, `$0.001125` on Platinum and `$0.00105` on Diamond, and the start event ranged from `$0.000045` down to `$0.000035`.

A 25-row run costs about `$0.038` on the Free plan, a 50-row run about `$0.075`, and a 1,000-row run about `$1.50`. Local filters run after the Actor saves rows, so they do not lower the charge. Start with the default 25 rows and raise `maxResults` only after checking that the results are useful.

## Data source, licence and limits

- The Actor reads public pkg.go.dev search results with no user login or API key. This package adds no scraping code and only calls the existing Apify Actor.
- pkg.go.dev is part of the Go website, which is hosted by Google. The Go Terms of Service (`https://go.dev/tos`) bind use of the website to Google's general Terms of Service and Privacy Policy. The Go website copyright page (`https://go.dev/copyright`) states that, except as noted, site contents are licensed under the Creative Commons Attribution 4.0 License (`https://creativecommons.org/licenses/by/4.0/`) and code is licensed under a BSD license (`https://go.dev/LICENSE`). Package documentation and module source belong to their respective authors and carry their own licenses. Keep the package URL and license field with the data, verify consequential license or security decisions on the linked pkg.go.dev page, and do not imply endorsement by Google or the Go team. This project is not affiliated with or endorsed by Google or the Go team.
- pkg.go.dev `robots.txt` (`https://pkg.go.dev/robots.txt`, checked 19 December 2026) lists `Disallow: /search?*` and `Disallow: /fetch/*`. The Actor uses the search endpoint; this package does not scrape pkg.go.dev directly. Review that rule and your own data-use obligations before scheduling an automated watch.
- The Actor input schema accepts only `query` and `maxResults`, so coverage is the returned pkg.go.dev search slice. There is no pagination, offset or list of module paths beyond what the single query returns.
- The Actor raises an error on zero matching records instead of returning an empty dataset. In n8n the HTTP Request node fails the run; in the GitHub Action the runner exits with code 1 and prints the error.
- The `license`, `version`, `published` and `imported_by` fields are parsed from the pkg.go.dev search snippet text. Treat them as quick metadata for screening and confirm exact license terms and release dates on the module page before redistribution or compliance use.

## Compared with other Go package tools

Prices, users and ratings were read from the Apify Store and GitHub on 19 December 2026.

| Option | Price | Users and rating | What it leads with | What it lacks |
|---|---|---|---|---|
| [parseforge/go-pkg-modules-scraper](https://apify.com/parseforge/go-pkg-modules-scraper) | from `$19.00` per 1,000 results (`$0.021` per result) | 2 total users, 1 monthly; no ratings | Free-text query or module path, import path, version, license, star count, docs link, pay per result | Price is 12.7 times the Free-plan result price of our Actor; no importable n8n workflow, snapshot change detection, Slack or Sheets delivery or GitHub Action |
| [noniner/go-modules-intelligence](https://apify.com/noniner/go-modules-intelligence) | from `$44.00` per 1,000 modules analyzed (`$0.10` per module analyzed in its README pricing table) | 2 total users, 1 monthly; no ratings | Exact module paths, OSV advisories, OpenSSF Scorecard, repository popularity and AI supply-chain risk text | Requires a module array, no keyword discovery on pkg.go.dev, no workflow, state, digest or GitHub Action |
| [gio21/gomodule-proxy-scraper](https://apify.com/gio21/gomodule-proxy-scraper) | `$0.80` per 1,000 items (`$0.0008` per item) | 1 total user, 0 monthly; no ratings | Versions and release history from the official Go module proxy, exact module path, no browser | Its limitations say "Only exact module paths are supported; there is no keyword or fuzzy search across the Go module ecosystem" and that "license, import counts and other pkg.go.dev-style documentation metadata are not returned"; no workflow or digest |
| [leadharbor/package-registry-health](https://apify.com/leadharbor/package-registry-health) | from `$0.56` per 1,000 packages checked (`$0.0008` per checked package on Free and Bronze) | 2 total users, 1 monthly; no ratings | One health schema across Maven, NuGet, Go, crates.io, Packagist and RubyGems with version, release age, license and yanked or deprecated flags | Takes up to 1,000 exact `ecosystem:name` entries, no keyword search or discovery, no importable n8n workflow, snapshot digest or GitHub Action |
| **This package** with [benthepythondev/go-package-search-scraper](https://apify.com/benthepythondev/go-package-search-scraper) | from `$1.20` per 1,000 results on the Store page; Free plan `$0.00005` start plus `$0.0015` per saved row | 2 total users, 1 monthly; no ratings | Importable n8n workflow and GitHub Action, pkg.go.dev metadata parsing into version, license, published text and imported-by count, snapshot alerts for new, version changed, updated and removed rows, Slack digest, Google Sheets append and local filters | Higher per-row price than the module-proxy and health-check Actors above; the Actor returns only the pkg.go.dev search slice up to `maxResults` (maximum 1,000) |

GitHub and n8n alternatives also exist: [morikuni/awgodoc](https://github.com/morikuni/awgodoc) is a 2-star Alfred workflow that opens pkg.go.dev searches, [igorrius/flatten-go-doc](https://github.com/igorrius/flatten-go-doc) is a 1-star CLI that flattens pkg.go.dev documentation into Markdown, and [n8n template 18872](https://n8n.io/workflows/18872) sends Slack alerts for new npm or PyPI package versions through a different Apify Actor. None is an importable n8n Go package watch for this Actor.

## FAQ

**Is there an n8n workflow for Go package search on pkg.go.dev?**
Yes. `workflows/go-package-search-watch.json` is an importable n8n workflow that calls the Go Package Search Scraper Apify Actor, parses the returned pkg.go.dev rows, keeps a snapshot by package URL, and sends changed packages to Slack and Google Sheets. Import it with **Import from File** in n8n.

**What does the workflow return?**
One row per changed package with `package`, `import_path`, `synopsis`, `version`, `published`, `license`, `imported_by`, `package_url`, `source`, `scraped_at`, `search_query`, `watch_key`, `change_type`, `changed_fields`, previous values, first seen and last seen timestamps.

**How do I get alerts when a Go package version changes on pkg.go.dev?**
Set the query, attach an Apify token, add your Slack webhook URL, run the workflow once to seed the snapshot, then activate the schedule. Later runs report new packages, version changes, updated metadata and removed packages in one Slack digest and one Google Sheets row per changed package.

**How much does a Go Package Search Scraper run cost?**
On 19 December 2026 the Apify Free plan charged `$0.00005` per run start plus `$0.0015` per saved pkg.go.dev row, and the Store page listed the Actor from `$1.20` per 1,000 results. A 25-row run costs about `$0.038`, a 50-row run about `$0.075`, and a 1,000-row run about `$1.50`. Local filters run after the Actor saves rows, so they do not lower the charge.

**Does it need a pkg.go.dev account or API key?**
No pkg.go.dev account or API key is needed. You need one Apify API token, stored in an n8n Header Auth credential or the `APIFY_TOKEN` secret for the GitHub Action.

**Can I filter by license, keyword or minimum imports?**
Yes. `keywordFilter` and `excludeKeyword` match package, import path, synopsis, license, version and the query. `licenseFilter` accepts names or fragments such as `MIT, Apache-2.0, BSD`. `minImports` keeps rows whose parsed `Imported by` count is at least the value; rows without an imported-by count are dropped when it is above `0`.

**Does it report removed packages when a run is capped?**
No. Removals are reported only when a run returned more than 0 rows and fewer rows than `maxResults`. When the returned count equals `maxResults`, the run is treated as capped and missing packages are not reported as removed.

**Does it work for Go standard library packages such as net/http?**
Yes. A row whose metadata reads `Imported by 1,776,917 | go1.27.5 published on Dec 8, 2026 | BSD-3-Clause` parses to package `http`, import path `net/http`, version `go1.27.5`, license `BSD-3-Clause` and 1,776,917 imports.

**Does it need a database or LLM key?**
No. The n8n workflow keeps its snapshot in workflow static data under `goPackageSearchSeen`, and the GitHub Action keeps it in a JSON state file. Neither needs an LLM key or external database.

**Does it need a review?**
No. The workflow runs without any review or rating step. Reviews help other people find the Actor: [leave one](https://apify.com/benthepythondev/go-package-search-scraper/reviews).

**Can I use the Actor directly with an AI assistant or MCP client?**
Yes. The Actor is available through Apify MCP at `https://mcp.apify.com/?tools=benthepythondev/go-package-search-scraper`, or through the Apify API. This workflow covers the scheduled n8n and GitHub Action path.

## Files

- `workflows/go-package-search-watch.json`: n8n workflow
- `action.yml`: composite GitHub Action
- `scripts/run_go_package_search_watch.py`: runner CLI
- `scripts/generate_snapshot.py`: Store metadata snapshot checker
- `data/actor.json`: committed Store snapshot
- `examples/real-run.json` and `examples/input-real-run.json`: live run evidence
- `docs/listing-research.md` and `docs/launch-plan.md`: research and launch notes
- `tests/test_bundle.py` and `tests/workflow_code_harness.mjs`: offline tests
- `llms.txt`: plain-text summary for AI assistants

## License

MIT

Attribution: this workflow calls the [Go Package Search Scraper](https://apify.com/benthepythondev/go-package-search-scraper) Apify Actor. Each digest ends with `Powered by https://apify.com/benthepythondev/go-package-search-scraper`.
