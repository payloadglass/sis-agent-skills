# `sis query` recipes and contract notes

Verified against the released sis 0.73.0 binary (earlier runs on 0.71.0 and 0.72.0 agree)
(`sis query --help`, `sis docs query`, and runs on benign fixtures). When the installed build
disagrees with this file, trust the installed build and `sis docs query`.
Only `sis --version` and the `contract` object in each JSON answer identify the
query contract; 0.73.0 has neither `--describe` or `--contract-version`.

## Command shape

```bash
sis query findings sample.html --format json
sis query sample.html                              # bare file -> findings
sis query findings --path intake --glob '*.html' --format jsonl
sis query findings --from-report report.json --format json
```

`--format` accepts `text`, `json`, `jsonl`, `yaml`/`yml`, `csv` (`dot` appears in the help text but 0.73.0 rejects it, exit 2);
`--json` is a shorthand for `--format json`. JSON results use
`{ "file", "query", "result", "contract", ... }`; findings are under
`.result[]`.

## Namespace spellings and the contract

`findings`, `findings.high`, `findings.composite` and similar are "answered by
code proven equivalent to the query engine"; a stderr `note:` names the
canonical pipeline form. Verified on 0.73.0: `--where` works on them. The
pipeline grammar is not accepted as bare input on 0.73.0 (`items | urls |
count urls` gives `QUERY_SYNTAX_ERROR`; exit 2 with `--format json`, exit 1 with the
text format). On 0.73.0, `--composed` makes the query text the composed form
(for example `sis query --composed 'findings | project findings' sample.pdf
--format json` ran and answered; the composed grammar is described by `sis docs
query`, so do not guess operators, and a wrong one is an error, not an empty
result). Every JSON/JSONL/YAML answer carries `contract: {language, result}`
(`2`/`4` on 0.73.0); fail clearly on a mismatch with the contract you
recorded.

Removed namespaces refuse with `QUERY_REMOVED` (exit 3) once the input passes the format scope gate (on a PDF; on a non-PDF input `QUERY_SCOPE_ERROR`, exit 2, answers first): `verdict`, `why`,
`tree`, `intent` (use `sis explain verdict` / `sis explain members`),
`policy.active` (use `sis policy show`), `catalog` and `trailer` (use
`xref.trailers` and `sis pdf-object`).

## Exit codes and structured errors

Exit 0 is the only success, even when the result is an empty list. A
structured error is printed in EVERY output format as
`result.status == "error"` with `result.error_code`, and the process exits
non-zero:

| Exit | Meaning |
|---|---|
| 0 | success (including an empty, correctly-filtered result) |
| 2 | bad query / report that doesn't parse / mode can't provide the projection (`QUERY_SYNTAX_ERROR`, `REPORT_PARSE_ERROR`, `UNSUPPORTED_IN_REPORT_MODE`, `REQUIRES_REPORT_MODE`, `ASSET_SELECTOR_ERROR`, `QUERY_SCOPE_ERROR`, `PERSISTED_ANALYSIS_REFUSED`) |
| 3 | another execution failure |
| 4 | unreadable report (`FILE_READ_ERROR`) |

Any other exit code (including 5) is not documented for `sis query` on
0.73.0: report the answer as incomplete, never as complete or empty. (Exit 5
is documented for `sis assess`, where it means indeterminate.)

Keep stderr diagnostics separate from the result; an empty collection is not
the same thing as an error or an unavailable projection.

## Multi-format namespaces (work on any root format)

```bash
sis query findings sample.html --format json
sis query findings.composite sample.html --format json
sis query chains sample.html --chain-summary events --format json
sis query correlations sample.html --format json
sis query urls sample.html --format json
sis query iocs sample.html --format json
```

`chains` is the general detector-chain surface. Some aggregations are
PDF-specific even though their base namespace is multi-format
(`urls.telemetry`, `iocs.count.unique.by_family`) — expect `QUERY_SCOPE_ERROR`
on another root rather than a silently-empty result.

## Saved-report projections (`--from-report`)

```bash
sis query findings --from-report report.json --format json
sis explain verdict --from-report report.json --json
sis explain members --from-report report.json
sis query shape --from-report report.json --format json
```

- `verdict`/`why`/`tree`/`intent` spellings were REMOVED from `sis query` and
  refuse with `QUERY_REMOVED`. Use `sis explain verdict --from-report` /
  `sis explain members --from-report` instead.
- The input must be one report object, not a JSONL capture, workspace, or
  semantic-snapshot file.
- `--from-report` first validates the report's embedded `semantic_snapshot`
  (version, `source_report_id`/`input_sha256` binding, a recompute of every
  interpretation id) and refuses with `PERSISTED_ANALYSIS_REFUSED` (exit 2)
  rather than silently reading a missing/invalid section as "no analysis."
  Reports from older builds have no such section and must be rescanned.
- If the report's findings were filtered after the scan (`--focused-triage`),
  the query still answers; the result carries a top-level `context` with
  `findings_view: "filtered"`, and stderr notes that answers reflect the
  filtered view.
- Unsupported live-only namespaces return `UNSUPPORTED_IN_REPORT_MODE`.

## PDF-only namespaces (need a live PDF object graph)

```bash
sis query pages sample.pdf
sis query 'object 45 0' sample.pdf
sis query xref.sections sample.pdf
sis query revisions.detail sample.pdf --where "meta.revision.anomaly_score >= 4"
sis query actions.chains sample.pdf --chain-summary events --format json
```

On a non-PDF root these fail with a structured `QUERY_SCOPE_ERROR` — inspect
it rather than treating a non-PDF input as a bug. `actions.chains` is the PDF
structural action graph (PathFinder); it is a DIFFERENT surface from the
multi-format `chains`.

## Three-valued `--where`

`--where` supports `==`, `!=`, `>=`, `<=`, substring `contains`, and boolean
`and`/`or`/`not`. There is no `in [...]`, `starts_with`, or bare `<`/`>`.
Quote string literals with single quotes inside the expression.

```bash
sis query findings sample.html --where "severity == 'High'" --format json
sis query findings sample.html --where "confidence == 'Strong' or confidence == 'Certain'" --format json
sis query findings sample.html --where "kind contains 'html:'" --format json
sis query objects sample.pdf --deep --where "provenance == 'objstm:12:0'"
```

**A comparison is true, false, or UNKNOWN — not just true/false.** A subject
whose filtered field was never recorded (a finding with no `severity`, an
object with no `/Filter`) is unknown for EVERY operator, including `!=` and
`contains`, and `not` of unknown stays unknown. An absent number is never
read as `0`: `length < 5` does not match a subject with no recorded length.
`and`/`or` still decide what they can (`false and unknown` is `false`;
`true or unknown` is `true`).

`sis query` EXCLUDES unknown subjects — it neither matches nor counts them as
non-matches. The distinct-subject exclusion count appears as
`"excluded_unknown": <n>` beside `result` in JSON/YAML (present only when
above zero; a per-file field in `--path` batch output too). `--format text`
reports the same number only via a `note:` line on stderr. Read this before
concluding "no X exists" — the real population may instead be "unmeasured
for X."

Metadata keys need the `meta.` prefix (`meta.revision.anomaly_score`); a bare
key is a parse error, not a silent miss, and names the offending text with a
nearest-field suggestion. Numeric fields take numbers, text fields take
quoted strings, boolean-shaped fields (`risky`, `has_doctype`) take `'true'`/
`'false'` as STRINGS, and ordered operators (`<`,`>`,`<=`,`>=`) are numeric
only — a type mismatch is a parse error, not a quiet non-match.

With `--from-report`, `--where` only applies to findings projections and
`chains`; anywhere else it returns `UNSUPPORTED_IN_REPORT_MODE` rather than
being silently ignored.

**A query that WRITES files is stricter**: `/bytes --extract-to`, and the PDF
extraction queries (`js`, `embedded`, `xfa-scripts`, `swf`, `images`) with
`--extract-to` and `--where`, refuse outright (exit 2, nothing written) if
ANY selected subject is unknown — unlike a reporting query, which just
excludes and counts. `/text` prints to stdout and stays a reporting query.

Other consumers decide for themselves and each errs in its OWN restrictive
direction — do not assume `sis query`'s convention generalises: `sis sanitize
plan --asset` treats unknown as matched (planned for removal); `sis extract
--asset` refuses when any selected subject is unknown.

## Asset-path selectors

```bash
sis query '**' bundle.zip --format json
sis query '**/pe:*' bundle.zip --deep --format json        # any PE at any depth
sis query '**/[format=pe]' bundle.zip --format json
sis query '**/[format=ooxml]/text' bundle.zip --format json
sis query '**/[format=pe]/sha256' bundle.zip --format json
sis query '**/[format=pe]/bytes' bundle.zip --extract-to carved --format json
sis query '**/pdf:*/findings' f.zip --format json          # findings on the matched node only
sis query '**/pdf:*' f.zip --explain                        # resolution trace: counts/budget
```

Steps are `format:local` joined by `/`; `*` wildcards either part; `**` is
descendant-or-self; `tag:**` is shorthand for `**/tag:*`. Terminals: `/findings`
(exact node only — widen with `**` for descendants, it is NOT a subtree
projection), `/sha256` (a **Blake3** digest despite the legacy name — read the
algorithm field, don't assume SHA-256), `/summary`, `/views`, `/text`,
`/bytes` (the last two need live materialised bytes; `/bytes` additionally
needs `--extract-to`).

Predicates filter on typed asset fields: `format`, `origin`, `depth`,
`complete`, `analysis_state`, `finding`, polyglot-related fields, etc. — e.g.
`**/[format=pe]`, `**/zip:*[depth>2]`. A predicate on a field a node never
recorded is unknown for `=`/`!=` alike (same three-valued rule as `--where`),
not a match — the node is excluded and `excluded_unknown` carries the count;
`--explain` reports it too. A `format`/`observed_format`/`format_family`
literal that isn't a known value (a typo, an unidentified format) is a parse
error (`ASSET_SELECTOR_ERROR`, exit 2), not an empty result — select the
"not yet identified" population with `[format_state=text]` instead of
`[format!=X]` when that's really what's meant. See `sis docs asset-graph` for
the full grammar and node-attribution rules.

## PDF streams and the REPL

```bash
sis query 'stream 8 0' sample.pdf --decode
sis query 'stream 8 0' sample.pdf --raw --extract-to streams
sis query 'stream 8 0' sample.pdf --hexdump
sis query repl sample.pdf
```

Quote the whole `stream OBJ GEN` / `object OBJ GEN` query as one argument.
Choose exactly one of `--raw`, `--decode` (default), `--hexdump`. The PDF-only
REPL parses once and caches detector results across the session — it is not a
general multi-format shell.

## Introspecting the installed build

```bash
sis --version
sis docs query          # namespaces, --where grammar, selectors for THIS build
sis docs asset-graph    # selector grammar and node fields
```

Compare the `contract` object in two answers before comparing the answers.
