# Outcome contract (sis 0.73.0)

Verified against the released sis 0.73.0 binary on self-authored benign fixtures
(a text file, an HTML file with a hidden element, an HTML file with a visible directive).

| Item | Value |
|---|---|
| Consumer profile for AI ingestion | `prof:llm-ingestion`, selected by `--profile ai-ingestion` |
| Other profiles | `prof:human-reader`, `prof:unknown` (also present in `outcomes.outcomes`) |
| JSON shape | `outcomes: {selected_profile, outcomes: [{profile, kind, code?, gaps[], basis, ...}]}` |
| Outcome kinds | `threat_shown`, `benign_within_scope`, `cannot_tell` |
| Can't-tell codes seen | `needs_intent_residue` (a visible directive), `budget_or_time_stop` (`--analysis-profile quick`); others exist (`unsupported_format`, `unidentified_format`, `unverified_structure`, `unresolved_contradiction`) |
| Exit codes | with `--fail-on anomalous`: threat 1, can't tell 6, otherwise 0. Without `--fail-on` a can't-tell scan exits 0 |
| Input binding | `input_sha256` in the report equals `sha256sum` of the input; `sis extract --safe --from-report` refuses a mismatch |
| Evidence a finding cites | `findings[].kind`, `title`, `severity`, `objects`, `evidence[]` (`offset`, `length`, `source`), `subgraph_path` |
| Text views | `sis extract INPUT --view human-visible|hidden-only-diff --for llm-ingestion` |

Not in 0.73.0 and not described by this skill as existing: `claim_classes`, a signed
attestation of the result, and residual hand-off packets.
