import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'go-package-search-watch.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.type === 'n8n-nodes-base.code');
assert.ok(node, 'workflow must contain the Code node');
assert.equal(node.name, 'Compare package snapshot');
const code = node.parameters.jsCode;

const realRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);
assert.equal(realRows.length, 10);

const settings = {
  query: 'jwt',
  maxResults: 25,
  keywordFilter: '',
  excludeKeyword: '',
  licenseFilter: '',
  minImports: 0,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};
const watchKey = 'query:jwt|limit:25|kw:|ex:|lic:|minimp:0';

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

const rowFor = (rows, importPath) => rows.find((row) => row.import_path === importPath || String(row.package || '').includes('(' + importPath + ')'));

// First run: every returned package is new, parsed and stored under the watch scope.
const state = {};
let out = runCode([realRows], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 10);
assert.equal(out[0].json.new_count, 10);
assert.equal(out[0].json.version_changed_count, 0);
assert.equal(out[0].json.updated_count, 0);
assert.equal(out[0].json.removed_count, 0);
assert.equal(out[0].json.subject, 'Go packages update: 10 new packages');
assert.equal(out[0].json.watch_key, watchKey);
assert.equal(out[0].json.max_results, 25);
assert.equal(out[0].json.query, 'jwt');
assert.equal(out[0].json.complete, true);
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.changes.length, 10);
assert.deepEqual(
  out[0].json.changes.map((change) => change.import_path),
  [
    'github.com/golang-jwt/jwt/v5',
    'golang.org/x/oauth2/jwt',
    'github.com/appleboy/gin-jwt/v2',
    'github.com/dgrijalva/jwt-go/v4',
    'github.com/go-chi/jwtauth/v5',
    'github.com/labstack/echo-jwt/v4',
    'github.com/gofiber/contrib/jwt',
    'github.com/gofiber/jwt/v3',
    'github.com/auth0/go-jwt-middleware/v2',
    'github.com/lestrrat-go/jwx/v4/jwt',
  ]
);

const first = out[0].json.changes[0];
assert.equal(first.package, 'jwt');
assert.equal(first.import_path, 'github.com/golang-jwt/jwt/v5');
assert.equal(first.version, 'v5.4.0');
assert.equal(first.published, 'Nov 30, 2026');
assert.equal(first.license, 'MIT');
assert.equal(first.imported_by, 18004);
assert.equal(first.package_url, 'https://pkg.go.dev/github.com/golang-jwt/jwt/v5');
assert.equal(first.source, 'pkg.go.dev');
assert.equal(first.search_query, 'jwt');
assert.equal(first.watch_key, watchKey);
assert.equal(first.change_type, 'new');
assert.equal(first.changed_fields, '');
assert.deepEqual(first.previous, {});
assert.ok(first.first_seen);
assert.equal(first.first_seen, first.last_seen);
assert.ok(first.synopsis.startsWith('Package jwt is a Go implementation of JSON Web Tokens'));

const relative = rowFor(out[0].json.changes, 'github.com/auth0/go-jwt-middleware/v2');
assert.equal(relative.version, 'v2.3.2');
assert.equal(relative.published, '3 days ago');
assert.equal(relative.imported_by, 129);
assert.equal(relative.synopsis, '');

const preview = rowFor(out[0].json.changes, 'github.com/dgrijalva/jwt-go/v4');
assert.equal(preview.version, 'v4.0.0-preview1');
assert.equal(preview.published, 'Jan 7, 2020');

assert.ok(out[0].json.digest.startsWith('Go packages update: 10 new packages\n\n1. jwt (github.com/golang-jwt/jwt/v5) (new)'));
assert.ok(out[0].json.digest.includes('version: v5.4.0 | license: MIT | imported by: 18,004 | published: Nov 30, 2026'));
assert.ok(out[0].json.digest.includes('Package: https://pkg.go.dev/github.com/golang-jwt/jwt/v5'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/go-package-search-scraper'));
assert.equal(Object.keys(state.goPackageSearchSeen[watchKey]).length, 10);

// Second run with the same rows reports nothing and keeps the snapshot.
out = runCode([realRows], state);
assert.deepEqual(out, []);
assert.equal(Object.keys(state.goPackageSearchSeen[watchKey]).length, 10);

// A new version becomes version_changed with the previous version and a readable delta.
const versionState = {};
runCode([realRows], versionState);
const bumped = structuredClone(realRows);
rowFor(bumped, 'github.com/golang-jwt/jwt/v5').metadata = 'Imported by 18,004 | v5.5.0 published on Dec 18, 2026 | MIT';
out = runCode([bumped], versionState);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.version_changed_count, 1);
assert.equal(out[0].json.subject, 'Go packages update: 1 version change');
const versionChange = out[0].json.changes[0];
assert.equal(versionChange.change_type, 'version_changed');
assert.equal(versionChange.changed_fields, 'version');
assert.equal(versionChange.previous.version, 'v5.4.0');
assert.equal(versionChange.version, 'v5.5.0');
assert.ok(out[0].json.digest.includes('version: v5.4.0 -> v5.5.0'));
assert.equal(versionState.goPackageSearchSeen[watchKey]['https://pkg.go.dev/github.com/golang-jwt/jwt/v5'].version, 'v5.5.0');

// A license or synopsis edit without a version move becomes updated.
const editState = {};
runCode([realRows], editState);
const relabeled = structuredClone(realRows);
const relabelRow = rowFor(relabeled, 'github.com/golang-jwt/jwt/v5');
relabelRow.metadata = 'Imported by 18,004 | v5.4.0 published on Nov 30, 2026 | Apache-2.0';
relabelRow.synopsis = 'Package jwt implements JSON Web Tokens.';
out = runCode([relabeled], editState);
assert.equal(out.length, 1);
assert.equal(out[0].json.updated_count, 1);
assert.equal(out[0].json.version_changed_count, 0);
assert.equal(out[0].json.subject, 'Go packages update: 1 updated package');
const edited = out[0].json.changes[0];
assert.equal(edited.change_type, 'updated');
assert.equal(edited.changed_fields, 'synopsis, license');
assert.equal(edited.previous.license, 'MIT');
assert.equal(edited.previous.synopsis, 'Package jwt is a Go implementation of JSON Web Tokens: http://self-issued.info/docs/draft-jones-json-web-token.html');
assert.ok(out[0].json.digest.includes('synopsis: Package jwt is a Go implementation of JSON Web Tokens: http://self-issued.info/docs/draft-jones-json-web-token.html -> Package jwt implements JSON Web Tokens.'));
assert.ok(out[0].json.digest.includes('license: MIT -> Apache-2.0'));

// Popularity moves and relative published text alone do not trigger alerts.
const quietState = {};
runCode([realRows], quietState);
const quiet = structuredClone(realRows);
rowFor(quiet, 'github.com/golang-jwt/jwt/v5').metadata = 'Imported by 19,500 | v5.4.0 published on Nov 30, 2026 | MIT';
rowFor(quiet, 'github.com/auth0/go-jwt-middleware/v2').metadata = 'Imported by 130 | v2.3.2 published on 4 days ago | MIT';
assert.equal(runCode([quiet], quietState).length, 0);

// A missing package on a complete result becomes removed and leaves the scope.
const listState = {};
out = runCode([realRows], listState);
assert.equal(out[0].json.count, 10);
const shorter = realRows.slice(0, 8);
out = runCode([shorter], listState);
assert.equal(out.length, 1);
assert.equal(out[0].json.removed_count, 2);
assert.equal(out[0].json.complete, true);
assert.equal(out[0].json.subject, 'Go packages update: 2 removed');
assert.equal(out[0].json.changes[0].change_type, 'removed');
assert.equal(out[0].json.changes[0].import_path, 'github.com/appleboy/gin-jwt/v2');
assert.equal(out[0].json.changes[0].previous.version, 'v2.10.3');
assert.ok(out[0].json.digest.includes('jwt (github.com/appleboy/gin-jwt/v2) (removed)'));
assert.ok(out[0].json.digest.includes('Package: https://pkg.go.dev/github.com/appleboy/gin-jwt/v2'));
assert.equal(Object.keys(listState.goPackageSearchSeen[watchKey]).length, 8);

// A full page equal to maxResults is treated as capped and never reports removals.
const cappedState = {};
const cappedConfig = { ...settings, maxResults: 10 };
const cappedKey = 'query:jwt|limit:10|kw:|ex:|lic:|minimp:0';
out = runCode([realRows], cappedState, cappedConfig);
assert.equal(out[0].json.complete, false);
assert.equal(out[0].json.new_count, 10);
const replaced = structuredClone(realRows);
replaced[9] = {
  package: 'fresh (example.com/fresh)',
  module_path: '(example.com/fresh)',
  synopsis: 'Fresh package.',
  metadata: 'Imported by 7 | v1.0.0 published on Dec 18, 2026 | MIT',
  package_url: 'https://pkg.go.dev/example.com/fresh',
  source: 'pkg.go.dev',
  scraped_at: '2026-12-19T07:00:00Z',
};
out = runCode([replaced], cappedState, cappedConfig);
assert.equal(out.length, 1);
assert.equal(out[0].json.complete, false);
assert.equal(out[0].json.removed_count, 0);
assert.equal(out[0].json.new_count, 1);
assert.equal(out[0].json.changes[0].import_path, 'example.com/fresh');
assert.equal(Object.keys(cappedState.goPackageSearchSeen[cappedKey]).length, 11);

// Local keyword, exclude, license and minimum import filters.
const keywordState = {};
out = runCode([realRows], keywordState, { ...settings, keywordFilter: 'middleware' });
assert.equal(out[0].json.new_count, 1);
assert.equal(out[0].json.changes[0].import_path, 'github.com/auth0/go-jwt-middleware/v2');
assert.equal(out[0].json.watch_key, 'query:jwt|limit:25|kw:middleware|ex:|lic:|minimp:0');

const excludeState = {};
out = runCode([realRows], excludeState, { ...settings, excludeKeyword: 'fiber' });
assert.equal(out[0].json.new_count, 8);
assert.equal(out[0].json.watch_key, 'query:jwt|limit:25|kw:|ex:fiber|lic:|minimp:0');
assert.ok(out[0].json.changes.every((change) => !change.import_path.includes('gofiber')));

const licenseState = {};
out = runCode([realRows], licenseState, { ...settings, licenseFilter: 'BSD' });
assert.equal(out[0].json.new_count, 1);
assert.equal(out[0].json.changes[0].license, 'BSD-3-Clause');

const bothLicenses = {};
out = runCode([realRows], bothLicenses, { ...settings, licenseFilter: 'MIT, BSD' });
assert.equal(out[0].json.new_count, 10);
assert.equal(out[0].json.watch_key, 'query:jwt|limit:25|kw:|ex:|lic:bsd,mit|minimp:0');

const importsState = {};
out = runCode([realRows], importsState, { ...settings, minImports: 500 });
assert.equal(out[0].json.new_count, 3);
assert.deepEqual(
  out[0].json.changes.map((change) => change.import_path),
  ['github.com/golang-jwt/jwt/v5', 'golang.org/x/oauth2/jwt', 'github.com/appleboy/gin-jwt/v2']
);
assert.equal(out[0].json.watch_key, 'query:jwt|limit:25|kw:|ex:|lic:|minimp:500');

const noImportsRow = structuredClone(realRows.slice(0, 1));
noImportsRow[0].metadata = 'v1.0.0 published on Dec 18, 2026 | MIT';
const emptyCountState = {};
out = runCode([noImportsRow], emptyCountState, { ...settings, minImports: 1 });
assert.deepEqual(out, []);
out = runCode([noImportsRow], emptyCountState, { ...settings, minImports: 0 });
assert.equal(out[0].json.changes[0].imported_by, null);

// Standard library rows parse go versions and keep the canonical pkg.go.dev path.
const stdlib = {
  package: 'http (net/http)',
  module_path: '(net/http)',
  synopsis: 'Package http provides HTTP client and server implementations.',
  metadata: 'Imported by 1,776,917 | go1.27.5 published on Dec 8, 2026 | BSD-3-Clause',
  package_url: 'https://pkg.go.dev/net/http',
  source: 'pkg.go.dev',
  scraped_at: '2026-12-19T07:00:00Z',
};
const stdState = {};
out = runCode([[stdlib]], stdState);
assert.equal(out[0].json.changes[0].package, 'http');
assert.equal(out[0].json.changes[0].import_path, 'net/http');
assert.equal(out[0].json.changes[0].version, 'go1.27.5');
assert.equal(out[0].json.changes[0].imported_by, 1776917);
assert.equal(out[0].json.changes[0].license, 'BSD-3-Clause');

// Filter order and case do not change the watch key; a new filter starts a new scope.
const scopeState = {};
const filterA = { ...settings, keywordFilter: 'OAuth, JWT', licenseFilter: 'MIT, BSD', minImports: 200 };
const filterB = { ...settings, keywordFilter: 'jwt; oauth', licenseFilter: 'bsd; mit', minImports: 200 };
out = runCode([realRows], scopeState, filterA);
assert.equal(out[0].json.watch_key, 'query:jwt|limit:25|kw:jwt,oauth|ex:|lic:bsd,mit|minimp:200');
const seenAfterA = out[0].json.new_count;
out = runCode([realRows], scopeState, filterB);
assert.deepEqual(out, []);
assert.equal(seenAfterA, 8);

// A no_results marker or empty response reports nothing and keeps the snapshot.
const markerState = {};
runCode([realRows], markerState);
out = runCode([[{ status: 'no_results' }]], markerState);
assert.deepEqual(out, []);
out = runCode([], markerState);
assert.deepEqual(out, []);
assert.equal(Object.keys(markerState.goPackageSearchSeen[watchKey]).length, 10);

// Query and maxResults defaults and clamps match the HTTP node expression.
const defaultState = {};
out = runCode([realRows], defaultState, { ...settings, query: '', maxResults: 0 });
assert.equal(out[0].json.query, 'http');
assert.equal(out[0].json.max_results, 25);
assert.equal(out[0].json.watch_key, 'query:http|limit:25|kw:|ex:|lic:|minimp:0');
const clampState = {};
out = runCode([realRows], clampState, { ...settings, maxResults: 5000 });
assert.equal(out[0].json.max_results, 1000);
assert.equal(out[0].json.watch_key, 'query:jwt|limit:1000|kw:|ex:|lic:|minimp:0');
const trimmedState = {};
out = runCode([realRows], trimmedState, { ...settings, query: '  jwt  ' });
assert.equal(out[0].json.query, 'jwt');

// Two version changes pluralize the subject.
const pluralState = {};
runCode([realRows], pluralState);
const twoBumped = structuredClone(realRows);
rowFor(twoBumped, 'github.com/golang-jwt/jwt/v5').metadata = 'Imported by 18,004 | v5.5.0 published on Dec 18, 2026 | MIT';
rowFor(twoBumped, 'golang.org/x/oauth2/jwt').metadata = 'Imported by 2,521 | v0.39.0 published on Dec 18, 2026 | BSD-3-Clause';
out = runCode([twoBumped], pluralState);
assert.equal(out[0].json.version_changed_count, 2);
assert.equal(out[0].json.subject, 'Go packages update: 2 version changes');

// Invalid settings fail loudly before the Code node emits items.
assert.throws(() => runCode([realRows], {}, { ...settings, query: 'x'.repeat(201) }), /200 characters/);
assert.throws(() => runCode([realRows], {}, { ...settings, minImports: -1 }), /non-negative integer/);
assert.throws(() => runCode([realRows], {}, { ...settings, minImports: 1.5 }), /non-negative integer/);
assert.throws(() => runCode([realRows], {}, { ...settings, keywordFilter: Array.from({ length: 21 }, (_, i) => 'kw' + i).join(',') }), /at most 20 entries/);
assert.throws(() => runCode([realRows], {}, { ...settings, keywordFilter: 'x'.repeat(81) }), /80 characters/);

console.log('workflow code harness: all checks passed');
