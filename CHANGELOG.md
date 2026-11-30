# Changelog

## Unreleased
Agent-first positioning; lands alongside sis 0.73. No version bump.

- New skill `sis-ingest-gate`: before an agent opens, extracts or feeds an untrusted file
  to an AI, run `sis scan --profile ai-ingestion` and act on the outcome (threat shown,
  benign within scope, can't tell / exit 6). Requires sis 0.73.0 or newer
  (`compatibility.json` `sis.ingest_gate_minimum`); stops with a message on older sis, and
  fails closed on any missing or inconsistent field, and offers the human-visible text (`sis extract --view`) as the ingestible output when ingestion is allowed. Runs inside the OS-sandbox recipe when
  one is available. Outcome field names are provisional until the 0.73 report contract is final.
- Listing description, display name and keywords lead with the job and with privacy
  (local, nothing uploaded, no network during a scan, no telemetry) and sandboxing.
- Every skill description rewritten with the words users say ("is this attachment safe to
  open", "before I extract it", "feed this to my RAG"); the three corpus skills are
  described as advanced analyst tools.
- README: "Why SIS for agents"; corpus skills under "For analysts".
- Plugin icon: the PayloadGlass mark (`assets/icon.png`, 1024 px; `assets/icon.svg`), set as `icon` in `.claude-plugin/plugin.json`.

Directory-listing preparation; no skill content changes and no version bump.

- Added `LICENSE` (MIT, copyright 2026 PayloadGlass) and a README Licence section.
- Added `.claude-plugin/plugin.json` with the directory listing fields; the marketplace
  entry now matches it (`strict: true`, same name, version and description).
- Added a root `plugin.json` (portable Agent Plugins manifest read by Codex).
- `validate_pack.py` checks that the manifests, marketplace entry and `LICENSE` agree.
- README install section: Claude Code marketplace commands and Codex notes.

## 0.3.2

Release for sis 0.72.0. Re-verified against the 0.72.0 code (the pre-tag build, which
still prints `sis 0.71.0`; only `--help`, `docs`, `explain`, `sandbox config` and scans
of benign files were run). The pack minimum stays 0.71.0; the new sandbox recipe needs
0.72.0.

- `sis-setup`: new recipe "scan untrusted files inside an OS sandbox"
  (`references/sandbox-recipe.md`). It calls `sis sandbox config --for <wrapper>`
  instead of embedding a config, says how to pick the wrapper per platform, carries the
  verification-status table, tells the agent to read the config's `Enforces` and
  `Does NOT enforce` header lines, and forbids running `sis sandbox eval` outside an OS
  sandbox (it executes the file's JavaScript and is never needed for a scan). Run here on
  Linux with `--for bwrap` against a benign text file; the report was written to the
  output directory.
- `sis-scan` and `sis-analyze` point to the recipe.
- `sis-query`: pipeline grammar is accepted only with `--composed` (0.72.0); `dot`,
  `--describe` and `--contract-version` are still not available; the contract is still
  language 2, result 4. A query parse error exits 2 with `--format json` and 1 with the
  text format.
- `sis-scan`: a new index path must end in `.db`, `.sqlite` or `.sqlite3`.
- macOS `sanitize release` note is version-scoped: 0.70.0 and 0.71.0 refuse; the 0.72.0
  release notes say it is fixed; not re-run for this pack. Internal tracking ids removed.
- Commands re-run against the 0.72.0 build on benign files: `scan` (`--emit json|sarif`,
  `--deep`, `--analysis-profile deep`, `--fail-on` all four values, directory batch),
  `scan --index --create-index`, `corpus sync|status|query`, `corpus correlate findings`,
  `explain format`, `query` (findings, findings.high with `--where`, chains, selectors,
  `--from-report`, removed namespaces exit 3). `corpus occurrences` and `corpus extract`
  were checked against `--help` only.
- Versions bumped to 0.3.2; `compatibility.json` records `tested_against` 0.72.0.


## 0.3.1

Accuracy release, verified against the released sis 0.71.0 binary (SHA256SUMS and
`gh attestation verify` checked; only `--help`, `docs`, `explain` and scans of
self-authored benign fixtures were run).

- Adds `sis-query` (the eighth skill), reconciled to 0.71.0. Drift fixed relative to the
  held draft: 0.71.0 has no `sis query --contract-version` or `--describe` (the helper now
  gates on `sis --version` and records the answer's `contract` object); the query pipeline
  grammar and `--format dot` are rejected; `--where` works on `findings` spellings;
  `policy.active`, `catalog`, `trailer`, `verdict`, `why`, `tree` and `intent` are removed
  (`QUERY_REMOVED`, exit 3); exit 5 is not documented for `sis query`.
- `sis explain-format` is now `sis explain format` everywhere (the canonical form).
- The release workflow no longer runs on pull requests; it runs for a pushed `v*` tag
  or a manual dispatch only.

## 0.3.0

Verified against the released sis 0.71.0 (minimum and tested against 0.71.0). 0.71
changed what a report means; an agent following 0.2.0 would have misread it. Nothing
is published by this repository until a tag is pushed.

Changed (report semantics, from sis 0.71.0 docs and verified on the binary):

- A file sis could not fully examine reads **Anomalous**, not Clean. It is a coverage
  statement, not evidence of a threat, and not a pass. Encrypted PDFs: streams sis
  cannot decrypt are not examined. The text report starts with a `Verdict:` line;
  omission reasons are typed (`stream:decode_failed`, `detector_cost_excluded`, ...).
- `--fail-on` accepts `none|suspicious|anomalous|malicious` and ranks Clean <
  Anomalous < Suspicious < Malicious (0.70.0 ordered them differently), a
  coverage-withheld Clean ranking as Anomalous. Verified: `--fail-on anomalous` is
  the lowest threshold that trips on not-fully-examined input; `suspicious` does not.
- Scoped assurance (ADR-0011) restated where the labels are explained
  (sis-scan, sis-triage, sis-analyze, sis-corpus-evaluate, helper output): Clean
  means nothing found in what sis examined, never safe; always report what was not
  examined.
- Corpus skills: `sis scan --index` and `sis corpus correlate` are now verified on
  a published binary (no longer "documented, not verified"). A new index requires
  `--create-index`; the old "a mistyped path may create an index" note is removed.
  `correlate` refuses when it skipped everything; `--allow-skips` overrides.
- `compatibility.json` minimum and tested_against 0.71.0, with the verified commands.
  `check_sis.sh` defaults to 0.71.0.

Fixed (helpers):

- `run_scan.py` read nothing from a directory (batch) report: it reported verdict
  and coverage as unknown. It now reports the worst `entries[].verdict_label`,
  coverage from `assurance_scope`/`coverage_withheld`, files that failed at batch
  level (`errors[]`) as not examined, and the count from `summary.total`; it also
  accepts `--fail-on anomalous`.
- `evaluate_corpus.py` read coverage only from `analysis_coverage`, absent from batch
  entries; it now uses `assurance_scope` and `coverage_withheld` and lists Anomalous
  entries as review candidates.
- `render_triage.py` states the Anomalous and scoped-assurance caveats.
- Smoke test fake emits the real 0.71 batch shape, including `errors[]`.

Known limits:

- sis 0.70.0 and 0.71.0 on macOS: `sis sanitize release` refuses (F4520, fix planned
  for 0.71.1). Scanning, `doctor` and `sanitize apply` work.

## 0.2.0

For sis 0.70.0 (minimum 0.70.0, tested against 0.70.0). Nothing is published by this repository until a tag is pushed.

Added:

- `sis-setup`: detect `sis`, compare its version with `compatibility.json`, and, only
  with explicit user approval, install a release archive after verifying its SHA-256
  against `SHA256SUMS` and its GitHub build attestation (`gh attestation verify`).
  It refuses a failed check, states plainly when `gh` is unavailable and provenance
  is therefore unverified, never pipes a download into a shell, and runs nothing
  before verification. Helpers: `check_sis.sh`, `install_verified.sh` (verify and
  extract only; the agent performs the approved download).
- Trigger cases for `sis-setup`, host discovery protocol (`evals/discovery-protocol.md`,
  not run), hosted-sandbox protocol and draft listing copy under `docs/`.

Changed:

- Minimum sis version is 0.70.0 (was 0.6.6) for all skills, declared in
  `compatibility.json`. `validate_pack.py` checks each skill states that minimum.
- `compatibility.json` now lists the commands verified against sis 0.70.0
  (`tested_contract`) separately from 0.71.0 behaviour that is documented but not
  yet verified against a published binary.
- Corpus skills: verified every command against 0.70.0 and added version-guarded
  notes: `sis scan --index` (0.71.0 and newer, opt-in) and `sis corpus correlate`
  (0.70.0 can report zero clusters for input it did not recognise; from 0.71.0 it
  fails non-zero when it skipped everything, and `--allow-skips` overrides). Added
  `sync --prune`, `--manifest`, `--reports`, `corpus extract --location` and the
  `--meta-key` filter. Nothing documented was found to be removed in 0.70.0.
- `sis-scan`: gate on `--fail-on suspicious`; 0.70.0's `--fail-on anomalous` does not
  trip on a Suspicious verdict. A `Clean` verdict does not show a file is safe.
- `sis-triage` helper no longer prints "unknown" for a version the report does not
  record; it says where to take it from.
- Removed a committed `__pycache__/*.pyc`; added `.gitignore`.
- CI workflow: default pack version 0.2.0; shell syntax check covers the new helpers.

Known limits:

- The 0.71.0-guarded notes in the corpus skills have not been verified against a published 0.71.0 binary.
- sis 0.70.0 on macOS: `sis sanitize release` does not start its worker (upstream
  known issue).

## 0.1.0

Initial CLI-only pack with six normalized skills:

- `sis-scan`
- `sis-triage`
- `sis-analyze`
- `sis-corpus-index`
- `sis-corpus-hunt`
- `sis-corpus-evaluate`

Also includes structural validation, behavioral smoke tests, deterministic release
ZIP generation, trigger evaluation cases, a Claude Code marketplace manifest,
and GitHub workflows for OpenAI/Codex-compatible ZIP assets.
