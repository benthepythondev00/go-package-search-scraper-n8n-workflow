#!/usr/bin/env python3
"""Run the Go Package Search Scraper Apify Actor and save new or changed Go packages.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~go-package-search-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/go-package-search-scraper"
DEFAULT_QUERY = "http"
DEFAULT_MAX_RESULTS = 25
MAX_RESULTS_LIMIT = 1000
MAX_QUERY_LENGTH = 200
MAX_FILTER_ENTRIES = 20
MAX_FILTER_LENGTH = 80
SNAPSHOT_FIELDS = (
    "package",
    "import_path",
    "synopsis",
    "version",
    "published",
    "license",
    "imported_by",
    "package_url",
    "source",
    "scraped_at",
    "search_query",
    "watch_key",
)
TRACKED_FIELDS = ("package", "import_path", "synopsis", "version", "license")
NUMERIC_FIELDS = ("imported_by",)
CHANGE_ORDER = {"new": 0, "version_changed": 1, "updated": 2, "removed": 3}
CHANGE_LABELS = {
    "new": ("new package", "new packages"),
    "version_changed": ("version change", "version changes"),
    "updated": ("updated package", "updated packages"),
    "removed": ("removed", "removed"),
}
CHANGE_DISPLAY = {
    "new": "new",
    "version_changed": "version changed",
    "updated": "updated",
    "removed": "removed",
}
VERSION_RE = re.compile(
    r"\b((?:v|go)\d+(?:\.\d+)*(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\b"
)
IMPORTED_RE = re.compile(r"Imported by\s+([\d,]+)", re.I)
PUBLISHED_RE = re.compile(r"published on\s+([^|]+)", re.I)


def clean(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).replace("\xa0", " ")).strip()


def clean_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return clean(value)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def num(value: object) -> int | float | None:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text.replace(",", ""))
    except ValueError:
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return int(number) if number.is_integer() else number


def parse_int(value: object, *, label: str, low: int, high: int, default: int) -> int:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError(f"{label} must be an integer between {low} and {high}")
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be an integer between {low} and {high}") from exc
    if not low <= number <= high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return number


def build_input(*, query: object = DEFAULT_QUERY, max_results: object = DEFAULT_MAX_RESULTS) -> dict:
    text = clean(query) or DEFAULT_QUERY
    if len(text) > MAX_QUERY_LENGTH:
        raise ValueError(f"query must be {MAX_QUERY_LENGTH} characters or fewer")
    limit = parse_int(
        max_results, label="max_results", low=1, high=MAX_RESULTS_LIMIT, default=DEFAULT_MAX_RESULTS
    )
    return {"query": text, "maxResults": limit}


def split_filter(value: object, *, label: str, limit: int = MAX_FILTER_ENTRIES, item_limit: int = MAX_FILTER_LENGTH) -> list[str]:
    if isinstance(value, (list, tuple)):
        parts = [clean(item) for item in value]
    else:
        parts = [part.strip() for part in re.split(r"[,\n;]+", str(value or ""))]
    items: list[str] = []
    for part in parts:
        if not part:
            continue
        if len(part) > item_limit:
            raise ValueError(f"each {label} entry must be {item_limit} characters or fewer")
        if part.lower() not in [item.lower() for item in items]:
            items.append(part)
    if len(items) > limit:
        raise ValueError(f"{label} accepts at most {limit} entries per run")
    return items


def build_filters(
    *,
    keyword_filter: object = "",
    exclude_keyword: object = "",
    license_filter: object = "",
    min_imports: object = 0,
) -> dict:
    keywords = split_filter(keyword_filter, label="keyword_filter")
    excludes = split_filter(exclude_keyword, label="exclude_keyword")
    licenses = split_filter(license_filter, label="license_filter")
    if min_imports is None or min_imports == "":
        minimum = 0
    elif isinstance(min_imports, bool):
        raise ValueError("min_imports must be a non-negative integer")
    else:
        try:
            minimum = int(str(min_imports).strip())
        except (TypeError, ValueError) as exc:
            raise ValueError("min_imports must be a non-negative integer") from exc
        if minimum < 0:
            raise ValueError("min_imports must be a non-negative integer")
    return {
        "keyword_filter": ", ".join(keywords),
        "exclude_keyword": ", ".join(excludes),
        "license_filter": ", ".join(licenses),
        "min_imports": minimum,
    }


def watch_key(payload: dict, filters: dict) -> str:
    query = clean(payload.get("query")) or DEFAULT_QUERY
    keywords = sorted({token.lower() for token in split_filter(filters.get("keyword_filter", ""), label="keyword_filter")})
    excludes = sorted({token.lower() for token in split_filter(filters.get("exclude_keyword", ""), label="exclude_keyword")})
    licenses = sorted({token.lower() for token in split_filter(filters.get("license_filter", ""), label="license_filter")})
    minimum = filters.get("min_imports", 0)
    return (
        f"query:{query.lower()}"
        f"|limit:{payload.get('maxResults', DEFAULT_MAX_RESULTS)}"
        f"|kw:{','.join(keywords)}"
        f"|ex:{','.join(excludes)}"
        f"|lic:{','.join(licenses)}"
        f"|minimp:{minimum}"
    )


def extract_rows(response: object) -> list[object]:
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    return list(rows) if isinstance(rows, list) else []


def valid_rows(response: object) -> list[dict]:
    out: list[dict] = []
    for row in extract_rows(response):
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        if clean(row.get("package")) or clean(row.get("module_path")) or clean(row.get("package_url")):
            out.append(row)
    return out


def parse_metadata(value: object) -> dict:
    metadata = clean(value)
    parts = [clean(part) for part in metadata.split("|")] if metadata else []
    license_name = parts[-1] if len(parts) >= 3 else ""
    imported = IMPORTED_RE.search(metadata)
    imported_by = int(imported.group(1).replace(",", "")) if imported else None
    version_match = VERSION_RE.search(metadata)
    version = version_match.group(1) if version_match else ""
    published_match = PUBLISHED_RE.search(metadata)
    published = clean(published_match.group(1)) if published_match else ""
    return {
        "imported_by": imported_by,
        "version": version,
        "published": published,
        "license": license_name,
    }


def package_identity(row: dict) -> str:
    return clean(row.get("package_url")) or clean(row.get("import_path")) or clean(row.get("package"))


def normalize_package(row: dict, scope_key: str, query: str = DEFAULT_QUERY, scraped_at: str = "") -> dict | None:
    raw_package = clean(row.get("package"))
    raw_module = clean(row.get("module_path"))
    if raw_module.startswith("(") and raw_module.endswith(")"):
        raw_module = clean(raw_module[1:-1])
    package = raw_package
    import_path = raw_module
    if " (" in raw_package and raw_package.endswith(")"):
        head, tail = raw_package.split(" (", 1)
        package = clean(head)
        import_path = clean(tail[:-1]) or raw_module
    if not import_path:
        import_path = package
    if not package:
        package = import_path
    if not package and not import_path:
        return None
    meta = parse_metadata(row.get("metadata"))
    package_url = clean(row.get("package_url"))
    return {
        "package": package,
        "import_path": import_path,
        "synopsis": clean(row.get("synopsis")),
        "version": meta["version"],
        "published": meta["published"],
        "license": meta["license"],
        "imported_by": meta["imported_by"],
        "package_url": package_url,
        "source": clean(row.get("source")) or "pkg.go.dev",
        "scraped_at": clean(row.get("scraped_at")) or scraped_at,
        "search_query": clean(query) or DEFAULT_QUERY,
        "watch_key": scope_key,
    }


def parse_packages(response: object, scope_key: str, query: str = DEFAULT_QUERY, scraped_at: str = "") -> list[dict]:
    packages: list[dict] = []
    seen: set[str] = set()
    for row in valid_rows(response):
        package = normalize_package(row, scope_key, query, scraped_at)
        if not package:
            continue
        identity = package_identity(package)
        if not identity or identity in seen:
            continue
        seen.add(identity)
        packages.append(package)
    return packages


def matches_filters(package: dict, filters: dict) -> bool:
    keywords = [token.lower() for token in split_filter(filters.get("keyword_filter", ""), label="keyword_filter")]
    excludes = [token.lower() for token in split_filter(filters.get("exclude_keyword", ""), label="exclude_keyword")]
    licenses = [token.lower() for token in split_filter(filters.get("license_filter", ""), label="license_filter")]
    haystack = " ".join(
        clean(package.get(field))
        for field in ("package", "import_path", "synopsis", "license", "version", "search_query")
    ).lower()
    if keywords and not any(token in haystack for token in keywords):
        return False
    if excludes and any(token in haystack for token in excludes):
        return False
    if licenses:
        current = clean(package.get("license")).lower()
        if not current or not any(token in current for token in licenses):
            return False
    minimum = filters.get("min_imports", 0) or 0
    if minimum > 0:
        imported = package.get("imported_by")
        if imported is None or imported < minimum:
            return False
    return True


def load_state(path: object) -> dict:
    text = clean(path)
    if not text:
        return {"scopes": {}}
    state_path = pathlib.Path(text)
    if not state_path.is_file():
        return {"scopes": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"scopes": {}}
    scopes = data.get("scopes") if isinstance(data, dict) else None
    return {"scopes": copy.deepcopy(scopes)} if isinstance(scopes, dict) else {"scopes": {}}


def save_state(path: object, state: dict) -> None:
    text = clean(path)
    if not text:
        return
    state_path = pathlib.Path(text)
    if state_path.parent and not state_path.parent.exists():
        state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = state_path.with_name(state_path.name + ".tmp")
    tmp_path.write_text(json.dumps(state, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp_path, state_path)


def field_value(field: str, row: dict) -> str:
    value = row.get(field)
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        number = float(value)
        return str(int(number)) if number.is_integer() else str(number)
    return clean(value)


def snapshot_of(row: dict, watch: str = "") -> dict:
    snap: dict = {}
    for field in SNAPSHOT_FIELDS:
        if field in ("watch_key", "first_seen", "last_seen"):
            continue
        value = row.get(field)
        if field in NUMERIC_FIELDS:
            number = num(value)
            snap[field] = int(number) if isinstance(number, (int, float)) else None
        else:
            snap[field] = clean(value)
    snap["watch_key"] = clean(watch) or clean(row.get("watch_key"))
    snap["first_seen"] = clean(row.get("first_seen")) or clean(row.get("scraped_at"))
    snap["last_seen"] = clean(row.get("last_seen")) or clean(row.get("scraped_at"))
    return snap


def sort_changes(changes: list[dict]) -> list[dict]:
    def sort_key(change: dict) -> tuple:
        imported = change.get("imported_by")
        number = int(imported) if isinstance(imported, (int, float)) else -1
        return (
            CHANGE_ORDER.get(change.get("change_type", ""), 9),
            -number,
            clean(change.get("import_path")).lower(),
            clean(change.get("package")).lower(),
        )

    return sorted(changes, key=sort_key)


def is_complete(raw_count: int, *, max_results: int) -> bool:
    return raw_count > 0 and raw_count < max_results


def detect_changes(
    candidates: list[dict],
    state: object,
    *,
    watch: str,
    raw_count: int,
    raw_ids: set[str],
    complete: bool,
) -> tuple[list[dict], dict]:
    scopes = dict(state.get("scopes") or {}) if isinstance(state, dict) else {}
    previous = dict(scopes.get(watch) or {}) if isinstance(scopes.get(watch), dict) else {}
    next_scope = dict(previous)
    changes: list[dict] = []
    for row in candidates:
        identity = package_identity(row)
        scraped = clean(row.get("scraped_at"))
        prev = previous.get(identity)
        if not isinstance(prev, dict):
            change = dict(row)
            change.update({
                "change_type": "new",
                "changed_fields": "",
                "previous": {},
                "first_seen": scraped,
                "last_seen": scraped,
                "watch_key": watch,
            })
            changes.append(change)
            next_scope[identity] = snapshot_of({**row, "first_seen": scraped, "last_seen": scraped}, watch)
            continue
        changed: list[str] = []
        previous_values: dict = {}
        for field in TRACKED_FIELDS:
            if field_value(field, prev) != field_value(field, row):
                changed.append(field)
                previous_values[field] = prev.get(field) if field in prev else ""
        first_seen = clean(prev.get("first_seen")) or scraped
        if not changed:
            snap = snapshot_of(prev, watch)
            snap["first_seen"] = first_seen
            snap["last_seen"] = scraped
            next_scope[identity] = snap
            continue
        change_type = "version_changed" if "version" in changed else "updated"
        change = dict(row)
        change.update({
            "change_type": change_type,
            "changed_fields": ", ".join(changed),
            "previous": previous_values,
            "first_seen": first_seen,
            "last_seen": scraped,
            "watch_key": watch,
        })
        changes.append(change)
        snap = snapshot_of(row, watch)
        snap["first_seen"] = first_seen
        snap["last_seen"] = scraped
        next_scope[identity] = snap

    if raw_count > 0 and complete:
        for identity in list(previous.keys()):
            if identity in raw_ids:
                continue
            prev = previous[identity]
            if not isinstance(prev, dict):
                continue
            snap = snapshot_of(prev, watch)
            change = {field: snap.get(field, "") for field in SNAPSHOT_FIELDS}
            change.update({
                "change_type": "removed",
                "changed_fields": "",
                "previous": snap,
                "first_seen": clean(prev.get("first_seen")),
                "last_seen": clean(prev.get("last_seen")),
                "watch_key": watch,
            })
            changes.append(change)
            next_scope.pop(identity, None)

    next_state = {"scopes": {**scopes, watch: next_scope}}
    return sort_changes(changes), next_state


def change_counts(changes: list[dict]) -> dict[str, int]:
    counts = {key: 0 for key in CHANGE_ORDER}
    for change in changes:
        kind = change.get("change_type")
        if kind in counts:
            counts[kind] += 1
    return counts


def count_label(kind: str, count: int) -> str:
    singular, plural = CHANGE_LABELS.get(kind, (kind, kind))
    return f"{count} {singular if count == 1 else plural}"


def format_subject(changes: list[dict]) -> str:
    if not changes:
        return "Go packages: 0 changes"
    counts = change_counts(changes)
    parts = [
        count_label(label, counts[label])
        for label in ("new", "version_changed", "updated", "removed")
        if counts[label]
    ]
    return f"Go packages update: {', '.join(parts)}"


def label_of(field: str) -> str:
    return clean(field).replace("_", " ")


def format_digest(changes: list[dict]) -> str:
    if not changes:
        return "Go packages: 0 changes"
    subject = format_subject(changes)
    lines: list[str] = []
    for index, change in enumerate(changes, start=1):
        kind = clean(change.get("change_type")) or "change"
        changed = [part.strip() for part in clean(change.get("changed_fields")).split(",") if part.strip()]
        previous = change.get("previous") if isinstance(change.get("previous"), dict) else {}
        details: list[str] = []
        if kind in ("version_changed", "updated") and changed:
            details.append(" | ".join(
                f"{label_of(field)}: {clean_value(previous.get(field)) or '(empty)'} -> "
                f"{field_value(field, change) or '(empty)'}"
                for field in changed
            ))
        meta: list[str] = []
        if clean(change.get("version")):
            meta.append(f"version: {clean(change.get('version'))}")
        if clean(change.get("license")):
            meta.append(f"license: {clean(change.get('license'))}")
        imported = change.get("imported_by")
        if isinstance(imported, (int, float)) and not isinstance(imported, bool):
            meta.append(f"imported by: {int(imported):,}")
        if clean(change.get("published")):
            meta.append(f"published: {clean(change.get('published'))}")
        name = clean(change.get("package")) or "package"
        import_path = clean(change.get("import_path"))
        title = f"{name} ({import_path})" if import_path and import_path != name else name
        block = [f"{index}. {title} ({CHANGE_DISPLAY.get(kind, kind)})"]
        if details:
            block.append(" | ".join(details))
        if meta:
            block.append(" | ".join(meta))
        if kind != "removed" and clean(change.get("synopsis")):
            synopsis = clean(change.get("synopsis"))
            if len(synopsis) > 280:
                synopsis = synopsis[:277].rstrip() + "..."
            block.append(f"Synopsis: {synopsis}")
        if clean(change.get("package_url")):
            block.append(f"Package: {clean(change.get('package_url'))}")
        lines.append("\n".join(block))
    return f"{subject}\n\n" + "\n\n".join(lines) + f"\n\nPowered by {ACTOR_URL}"


def request_actor(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "go-package-search-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<GO_PKG_EOF\n{value}\nGO_PKG_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def write_text(path: object, text: str) -> str:
    target = clean(path)
    if not target:
        return ""
    output_path = pathlib.Path(target)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")
    return str(output_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Go Package Search Scraper Actor and save changed packages.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("GO_PKG_APIFY_TOKEN"))
    parser.add_argument("--query", default=os.environ.get("GO_PKG_QUERY", DEFAULT_QUERY))
    parser.add_argument("--max-results", default=env_int("GO_PKG_MAX_RESULTS", DEFAULT_MAX_RESULTS))
    parser.add_argument("--keyword-filter", default=os.environ.get("GO_PKG_KEYWORD_FILTER", ""))
    parser.add_argument("--exclude-keyword", default=os.environ.get("GO_PKG_EXCLUDE_KEYWORD", ""))
    parser.add_argument("--license-filter", default=os.environ.get("GO_PKG_LICENSE_FILTER", ""))
    parser.add_argument("--min-imports", default=os.environ.get("GO_PKG_MIN_IMPORTS", "0"))
    parser.add_argument("--state-file", default=os.environ.get("GO_PKG_STATE_FILE", "go-package-search-state.json"))
    parser.add_argument("--output", default=os.environ.get("GO_PKG_OUTPUT_PATH", "go-package-search.json"))
    parser.add_argument("--digest-output", default=os.environ.get("GO_PKG_DIGEST_PATH", "go-package-search-digest.txt"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("GO_PKG_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--now", default=None, help="Override the scraped_at timestamp for tests (ISO 8601)")
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and filters without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(query=args.query, max_results=args.max_results)
        filters = build_filters(
            keyword_filter=args.keyword_filter,
            exclude_keyword=args.exclude_keyword,
            license_filter=args.license_filter,
            min_imports=args.min_imports,
        )
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    key = watch_key(payload, filters)
    if args.dry_run:
        print(json.dumps(
            {
                "endpoint": args.endpoint,
                "input": payload,
                "watch_key": key,
                "state_file": args.state_file,
                "filters": filters,
            },
            indent=2,
        ))
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    scraped_at = args.now or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        response = request_actor(args.endpoint, payload, args.token, probe=args.probe)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    raw = valid_rows(response)
    all_packages = parse_packages(response, key, payload["query"], scraped_at)
    candidates = [row for row in all_packages if matches_filters(row, filters)]
    raw_ids = {package_identity(row) for row in all_packages}
    complete = is_complete(len(raw), max_results=payload["maxResults"])
    if args.state_file:
        state = load_state(args.state_file)
        changes, next_state = detect_changes(
            candidates,
            state,
            watch=key,
            raw_count=len(raw),
            raw_ids=raw_ids,
            complete=complete,
        )
        save_state(args.state_file, next_state)
    else:
        changes = []
        for row in candidates:
            change = dict(row)
            change.update({
                "change_type": "new",
                "changed_fields": "",
                "previous": {},
                "first_seen": scraped_at,
                "last_seen": scraped_at,
                "watch_key": key,
            })
            changes.append(change)
        changes = sort_changes(changes)

    digest = format_digest(changes)
    output_path = clean(args.output)
    if output_path:
        write_text(output_path, json.dumps(changes, indent=2, ensure_ascii=False) + "\n")
    digest_path = write_text(args.digest_output, digest + "\n")

    counts = change_counts(changes)
    print(digest)
    if output_path:
        print(f"\nSaved {len(changes)} changed package rows to {output_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(changes)),
                "new_count": str(counts["new"]),
                "version_changed_count": str(counts["version_changed"]),
                "updated_count": str(counts["updated"]),
                "removed_count": str(counts["removed"]),
                "digest": digest,
                "output_path": output_path,
                "digest_path": digest_path,
                "watch_key": key,
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
