# Changelog

## 0.4.0 (2026-12-14)

Verified against the released **sis 0.73.0** (`sis-v0.73.0-x86_64-unknown-linux-gnu.tar.gz`,
checked against `SHA256SUMS`). Only `--help`, `docs`, `explain`, `doctor`, `sandbox config`,
`extract`, `query`, `assess` and scans of self-authored benign fixtures were run: no corpus
samples, no hostile files, no network. The minimum sis version is now **0.73.0** for the whole
pack (it was 0.71.0).

Why: the pack is now agent-first (check an untrusted file before an agent opens, extracts or
ingests it), the AI-ingestion consumer profile and its outcomes exist only from sis 0.73.0, and
a line-by-line drift check against the released binary (plans/20261214-skills-drift-073.md in
the PO repository) found fields the 0.71-era text still named.

Reshape (from PR #7): eight skills become six.

- `sis-ingest-gate` (new, from PR #10): runs `sis scan --profile ai-ingestion` and maps the
  three outcomes (threat shown, benign within the examined scope, can't tell) to a decision,
  ingesting only the human-visible text (`sis extract --view human-visible --for llm-ingestion`)
  and reporting hidden text separately. Fixes below.
- `sis-scan` absorbs `sis-analyze` (explicit `--analysis-profile` and resource limits; the
  posture is read back from the report). `sis-investigate` = `sis-query` + explain + the triage
  method. `sis-assess` (new): `sis assess --for ai-ingest`, exit 5 is not safe. `sis-corpus` =
  index + hunt + evaluate. `sis-setup` gains `sis doctor` and `sis docs`.
- The six v0.3.x skills `sis-triage`, `sis-analyze`, `sis-query`, `sis-corpus-index`,
  `sis-corpus-hunt` and `sis-corpus-evaluate` are removed (folded in).
- Safety rules in `references/safety.md`, identical in every skill and checked by
  `validate_pack.py`. `scripts/check_contract_drift.py` asserts every `tested_contract`
  command and flag exists in the sis named by `SIS_BIN`.
- Agent-first positioning (PR #10): README, plugin manifests and marketplace descriptions.

`sis-ingest-gate` fixes (outside review of the helper, reproduced against 0.73.0):

- The helper read a singular `outcome`, which 0.73.0 does not emit, so every benign scan stopped
  with "no outcome field". It now reads `outcomes`, `{selected_profile, outcomes: [{profile, kind,
  code?, gaps[], basis}]}`, judges the `prof:llm-ingestion` entry and requires it to be the
  `selected_profile`.
- It did not pass `--fail-on`, so a can't-tell scan exited 0 and the exit-6 branch could never
  fire. It now passes `--fail-on anomalous` (can't tell exits 6, a shown threat exits 1) and
  still stops when the exit code and the outcome disagree.
- Same-input guarantee: the input is hashed (SHA-256) while it is copied to a private read-only
  path; every sis command reads that copy; the report's `input_sha256` must equal the hash; the
  copy and the original are re-hashed after the last sis command; any change, or an
  unreadable input, gives `stop` and removes any derivative text. The agent consumes only
  `ingestible-human-visible.txt`. `--view` takes no report, so the helper binds it by hash;
  `sis extract --safe --from-report` also refuses a mismatched `input_sha256`.
- Output directory safety: the helper refuses a non-empty directory it did not create and an input inside the output directory, and clears its own earlier results before every run (so a stale report or ingestible text cannot be mistaken for the current run).
- Tests (`scripts/smoke_test.py`): the 0.73.0 `outcomes` shape, exit 6 only with `--fail-on`,
  a wrong `selected_profile`, a wrong `input_sha256`, and the original changing during the scan
  or during extraction.

Drift fixes against 0.73.0 (every changed, missing or gap row of the drift table):

- `sis-scan`: batch entries have no `coverage_withheld`; use `assurance_scope`
  (`coverage`, `gaps`, `nodes_examined`) and `summary`. The posture is
  `analysis_posture.posture_id`, `scan_options_digest`, `scan_profile_id` and
  `scan_context_fingerprint` (which carries `deep_scan=`); `analysis_posture.features` is empty.
  `quick` yields `cannot_tell (budget_or_time_stop)` outcomes and an ingest label of `none`.
  `run_scan.py` and `evaluate_corpus.py` no longer read `coverage_withheld`.
- `sis-corpus`: `sis scan` has no `--create-index` flag (exit 2); `sis corpus sync` creates a new
  index. `coverage_withheld` replaced as above.
- `sis-investigate`: adds `sis explain coverage` and `sis explain integrity` (live `coverage`
  runs at a runtime posture, so `run_explain.py` treats it like `claim`); `--composed` is
  available on 0.73.0; `verdict` is `QUERY_REMOVED` (exit 3) only after the PDF scope gate
  (`QUERY_SCOPE_ERROR`, exit 2, on other inputs).
- `sis-setup`: `sis sandbox config --for bwrap` is verified on 0.73.0.
- `sis-assess`: `extract --safe --from-report` fails closed when the report's `input_sha256`
  does not match the file (verified), so the digest binding is documented as sis's own.
- Minimum raised to 0.73.0 in every skill, `check_sis.sh`, `run_explain.py`, `run_query.py`,
  `compatibility.json` and `validate_pack.py`.
- Not added: `claim_classes` (absent in 0.73.0).

## 0.3.3 (2026-12-02)

- Hosts: opencode is now `tested` (opencode 2.2.1, 2026-12-02, `.agents/skills/`; `sis-setup`
  and `sis-scan` discovered, loaded and followed against sis 0.72.1 on a benign text file;
  the other six skills spec-compatible, not run). pi is `tested` too (pi 1.7.0, 2026-12-02, project
  `.agents/skills/`; `sis-setup` and `sis-scan` discovered, loaded and followed; `sis-setup`
  correctly reported a missing `SIS_BIN` and resolved an installed sis 0.71.0). `compatibility.json` gains `host_tests`; README host
  notes added, recommending the shared `.agents/skills/` path.
- Static check of all eight `SKILL.md` files against the Agent Skills specification found
  no violations (name = directory, lowercase-hyphen names, descriptions 356-605 characters,
  `compatibility` at most 335, only spec fields, bodies under 160 lines, no references
  outside the skill directory). No skill content changed.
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
