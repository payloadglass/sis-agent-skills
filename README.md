# SIS Agent Skills

**Check untrusted files before your agent opens, extracts or ingests them.** Agent skills
for Claude Code and Codex that run the PayloadGlass SIS command-line scanner on your own
machine: PDFs, Office documents, HTML, email and archives, checked for malicious content,
hidden text and prompt-injection risk, with evidence for every finding and a plain account
of what was not examined.

This package is deliberately **CLI-only**. It teaches an agent how to use an
installed `sis` binary and how to interpret SIS JSON without executing or
rendering the analysed artefact. A later release may add typed MCP tools without
changing the role boundaries or output contracts defined here.

## Why SIS for agents

In order of what matters first. Points marked **(0.73)** need sis 0.73, which is not yet
released (sis 0.72.1 is the current release).

**1. Safe to use on confidential and hostile files**

- **Private: nothing leaves your machine.** Everything runs locally. Files are never
  uploaded, scanning makes no network requests, there is no telemetry and no account.
  Unlike a cloud scanning service, an agent can check confidential, regulated or customer
  documents without leaking them. The only network use is `sis update` (when you run it)
  and the setup skill's release download (only after you approve it). A report contains
  strings extracted from the sample and stays where you write it, so treat it with the
  sensitivity of the file.
- **Sandboxed.** `sis scan` never runs the file: it reads structure and never executes a
  payload. It does parse hostile bytes, so sis generates a ready-made OS-sandbox wrapper
  for itself (`sis sandbox config --for <bwrap|systemd|podman|docker|macos>`; Windows
  Sandbox is a preview). The pack's sandbox recipe (sis 0.72.0 or newer) and
  `sis-ingest-gate` use it where one is available: no network, the input read-only, one
  writable output directory. That limits what a parser bug could reach; it says nothing
  about the file. The optional JavaScript evaluation (`--dynamic-analysis-policy sandboxed`)
  is separate: it runs in an embedded, bounded interpreter inside the sis process and is
  **not** an OS sandbox.

**2. Built for AI ingestion (0.73)**

- **A judgement for the consumer.** What is safe for a person to read is not the same as
  what is safe for an AI pipeline to ingest. `--profile ai-ingestion` judges a file for an AI
  consumer and answers with one of three outcomes: threat shown, benign within the examined
  scope, or can't tell (exit code 6). The `sis-ingest-gate` skill acts on it.
- **Clean text for RAG: ingest only what a human would see.** sis's text-visibility views
  extract the human-visible text (`sis extract --view human-visible`) and report the
  concealed text separately (`--view hidden-only-diff`): text a person cannot see but a
  model will read. Hidden-text detection for HTML and PDF is part of 0.73.

**3. Receipts and residuals: why an agent can trust it and act on it**

- **Receipts.** Every finding carries its evidence: what was found, where (object, offset,
  evidence span), in which nested member, and by which rule, so an agent can cite or
  re-check it instead of trusting a green tick.
- **Honest coverage.** "Not examined" is never "clean". A result states what was examined
  and what was not.
- **Residuals handed back.** When sis cannot settle something, it says what it could not
  examine or decide and why (typed can't-tell reasons and coverage gaps (0.73)), so the
  agent can route the remainder to a sandbox, a person or a stricter policy instead of
  guessing. Fuller hand-off packets are planned for a later release.

**4. Built for agents to act on**

- Exit codes to branch on (including the can't-tell code 6 in 0.73), JSON and SARIF output,
  and `sis query` for a precise question instead of parsing a large report.
- Deterministic: the same bytes and options give the same report. The one stated exception
  is the email lane's wall-clock guard, which a very slow machine can change.

**5. Careful with hostile input**

- A bounded Rust engine with strict resource budgets; a limit that stops analysis is
  reported as not examined. The format parsers contain no `unsafe` code (sis's own
  statement). sis links no third-party native libraries; C compiled inside a Rust crate is
  admitted only through a reviewed allowlist enforced in the project's merge gate.
- Releases are published with checksums and a build attestation, which the setup skill
  checks before it installs anything.
- Fuzz targets exist for many of the format parsers; they are not yet run on a schedule,
  so no fuzzing coverage is claimed.

**6. Evasion-aware**

- Polyglot files, format-within-format nesting, format masquerade and declared-versus-actual
  type are analysed as one nested structure, and the techniques behind the findings are
  catalogued.

**7. Human hand-off**

- A person can open the same file in the local, in-browser Workbench
  (<https://workbench.payloadglass.com>); the analysis runs in the browser and the file is
  not uploaded.

**8. Multilingual**

- The hidden-instruction checks declare which languages they examined; text outside that
  scope is stated as not examined rather than passed.

SIS is prerelease (pre-1.0) software. A result is a statement about what was examined,
never a guarantee that a file is safe.

## Included skills

### For agents handling untrusted files

| Skill | Purpose |
|---|---|
| `sis-ingest-gate` | **Start here.** Before an agent opens, extracts or feeds an untrusted file to an AI, scan it with `--profile ai-ingestion` and act on the outcome (sis 0.73 or newer). |
| `sis-setup` | Detect `sis`, check its version, and (with your approval) install it from the official release after checksum and attestation checks. Includes a recipe for scanning untrusted files inside an OS sandbox (sis 0.72.0 or newer). |
| `sis-scan` | Run bounded single-file or directory scans and preserve machine-readable evidence. |
| `sis-triage` | Turn a SIS report into an operational triage decision with explicit uncertainty. |
| `sis-analyze` | Compare baseline and deep analysis for one sample and produce analyst artefacts. |
| `sis-query` | Run a targeted `sis query` projection (findings, chains, structure, asset selectors) against one file or saved report. |

### For analysts

Advanced tools for bulk research over many samples. They are not for checking a single file.

| Skill | Purpose |
|---|---|
| `sis-corpus-index` | Build, update, and verify a persistent SIS corpus index. |
| `sis-corpus-hunt` | Query an index for findings, metadata, identities, coverage, and reused assets. |
| `sis-corpus-evaluate` | Evaluate a corpus, compare a baseline, and identify regressions and candidates. |

Each skill is self-contained. Its `SKILL.md` references only files inside that
skill directory so that an individual skill ZIP can be installed independently.

## Requirements

- SIS CLI `0.71.0` or newer on `PATH` (`sis-ingest-gate` needs `0.73.0` or newer), or set `SIS_BIN` to the executable. SIS is prerelease (pre-1.0), so output fields and verdicts can change between minor versions. The `sis-setup` skill checks the version and can install a verified binary.
- Python 3.10 or newer for the deterministic helper scripts.
- A POSIX shell for the corpus index and hunt wrappers.
- Local filesystem access to the artefacts and output directory.

The helper scripts use only the Python standard library and shell built-ins.
They do not upload samples or reports, do not make network requests, and send no
telemetry. `sis-setup` never downloads anything itself: when you approve an
install, the agent fetches the release archive and `SHA256SUMS` with explicit
commands, and the helper only verifies and extracts them.

## Validate the pack

```bash
python3 -I scripts/validate_pack.py
python3 -I scripts/smoke_test.py
```

## Build release ZIPs

```bash
python3 -I scripts/build_release.py --version 0.3.2
```

This produces:

- one complete pack ZIP;
- one independently installable ZIP for each skill;
- `SHA256SUMS` covering every release asset.

The workflow in `.github/workflows/release.yml` runs structural validation,
helper smoke tests, and the same packaging steps. On a `v*` tag it attaches the
generated ZIPs to the GitHub release; on manual dispatch it publishes them as a
workflow artefact only.

## Host installation notes

The directory layout follows the Agent Skills standard: each skill is a folder
with a `SKILL.md` entry point and optional `scripts/`, `references/`, and
`assets/` directories.

- **Claude Code:** run `/plugin marketplace add payloadglass/sis-agent-skills`, then
  `/plugin install sis-agent-skills --marketplace payloadglass/sis-agent-skills`.
  The manifests are `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`.
- **Codex:** the repository root carries a portable `plugin.json` (see the Codex
  "Package and distribute plugins" docs); the nine skills are discovered from `skills/`.
  Until a Codex marketplace entry is published, upload a per-skill ZIP from
  `dist/skills/` or copy the skill directories into the repository skill directory.
- **OpenAI/ChatGPT:** upload one of the per-skill ZIPs generated under `dist/skills/`.
- **Repository-local agents:** copy or link the desired skill directories into
  the host's repository skill directory.

## Licence

The skills and helper scripts in this repository are released under the MIT licence
(see `LICENSE`). The `sis` binary that they install and drive is a separate product
under its own terms; this licence does not cover it.

## Safety model

SIS analyses hostile content. Agents using these skills must:

- never execute, render, preview, or open an untrusted sample in its native app;
- use SIS JSON as the evidence source rather than scraping human output;
- report analysis coverage and omissions before drawing negative conclusions;
- separate observed evidence, SIS-derived conclusions, and analyst hypotheses;
- require explicit confirmation for deletion, quarantine, upload, or sharing;
- avoid placing raw secrets or sensitive sample content in summaries.

See `SECURITY.md` and each skill's local guardrails for the full contract.

## Versioning

The pack is versioned independently of SIS. Compatibility is declared in
`compatibility.json`; individual skill frontmatter also states its runtime
requirement. CLI contract changes require a pack compatibility update and a
release note.
