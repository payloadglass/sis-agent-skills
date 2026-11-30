# Outcome contract (sis 0.73, provisional field names)

Status: the JSON field names below are from sis's design and contract sources, not from a
released 0.73 binary. Finalise them against the 0.73 report contract before relying on
them; the helper reads them in one place (`FIELD ACCESS` in `scripts/ingest_gate.py`).

| Item | Source | Value |
|---|---|---|
| Consumer profile for AI ingestion | `sis-contract-report/src/consumer_profile.rs` | `prof:llm-ingestion` (selected by `--profile ai-ingestion`) |
| Other profiles | same | `prof:human-reader`, `prof:unknown` |
| Outcome kinds | `design/20261124-verdict-pipeline.md` 3.1 | threat shown, benign within scope, can't tell |
| JSON shape | same, 3.5 | `outcome { kind, profile, code?, gaps[], basis }` |
| Can't-tell codes | `sis-contract-report/src/gap_reason.rs` | `unsupported_format`, `unidentified_format`, `budget_or_time_stop`, `unverified_structure`, `unresolved_contradiction`, `needs_intent_residue` (more may be added) |
| Exit code for can't tell | `sis/src/exit_codes.rs`, design 3.4 | 6 |
| Evidence a finding cites | `sis-core/src/model.rs` | `findings[].kind`, `title`, `severity`, `objects`, `evidence[]` (`offset`, `length`, `source`), `subgraph_path` |

Not available in 0.73 and not described by this skill as existing: a signed attestation of
the result (planned for a later release) and residual hand-off packets (planned).
