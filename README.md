# SIS Agent Skills

Portable Agent Skills for using the SIS command-line interface to scan, triage,
analyse, index, hunt, and evaluate hostile document content.

This package is deliberately **CLI-only**. It teaches an agent how to use an
installed `sis` binary and how to interpret SIS JSON without executing or
rendering the analysed artefact. A later release may add typed MCP tools without
changing the role boundaries or output contracts defined here.

## Included skills

| Skill | Purpose |
|---|---|
| `sis-setup` | Detect `sis`, check its version, and (with your approval) install it from the official release after checksum and attestation checks. Includes a recipe for scanning untrusted files inside an OS sandbox (sis 0.72.0 or newer). |
| `sis-scan` | Run bounded single-file or directory scans and preserve machine-readable evidence. |
| `sis-triage` | Turn a SIS report into an operational triage decision with explicit uncertainty. |
| `sis-analyze` | Compare baseline and deep analysis for one sample and produce analyst artefacts. |
| `sis-query` | Run a targeted `sis query` projection (findings, chains, structure, asset selectors) against one file or saved report. |
| `sis-corpus-index` | Build, update, and verify a persistent SIS corpus index. |
| `sis-corpus-hunt` | Query an index for findings, metadata, identities, coverage, and reused assets. |
| `sis-corpus-evaluate` | Evaluate a corpus, compare a baseline, and identify regressions and candidates. |

Each skill is self-contained. Its `SKILL.md` references only files inside that
skill directory so that an individual skill ZIP can be installed independently.

## Requirements

- SIS CLI `0.71.0` or newer on `PATH`, or set `SIS_BIN` to the executable. SIS is prerelease (pre-1.0), so output fields and verdicts can change between minor versions. The `sis-setup` skill checks the version and can install a verified binary.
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
  "Package and distribute plugins" docs); the eight skills are discovered from `skills/`.
  Until a Codex marketplace entry is published, upload a per-skill ZIP from
  `dist/skills/` or copy the skill directories into the repository skill directory.
- **OpenAI/ChatGPT:** upload one of the per-skill ZIPs generated under `dist/skills/`.
- **opencode (tested, 2026-12-02, opencode 2.2.1):** put the skills in `.agents/skills/`
  (project) or `~/.agents/skills/` (user). opencode also reads `.opencode/skills/` and
  `~/.config/opencode/skills/`, and the Claude-compatible `.claude/skills/` and
  `~/.claude/skills/`; project directories are searched from the working directory upward.
  Skill IDs come from the directory name. Live run: `sis-setup` (found `SIS_BIN`, reported
  sis 0.72.1) and `sis-scan` (scanned a benign text file, reported coverage `partial`) were
  discovered, loaded and followed through `opencode run`. The other six skills are
  spec-compatible but were not run. The pack's frontmatter uses only `name`,
  `description`, `compatibility` and `metadata`, so there are no host-specific fields.
- **pi (tested with pi 1.7.0):** put the skills in `~/.pi/agent/skills/` (user) or the
  shared `~/.agents/skills/` and project `.agents/skills/` (searched up to the repository
  root); `/skill:sis-scan` forces a skill. Tested 2026-12-02: `sis-setup` and `sis-scan`.
- **Recommended shared path:** `.agents/skills/` (project) or `~/.agents/skills/` (user) is
  read by Codex, opencode and pi, so one copy serves all three:
  `mkdir -p .agents/skills && cp -r skills/* .agents/skills/`.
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
