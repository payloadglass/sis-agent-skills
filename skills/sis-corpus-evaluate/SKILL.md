---
name: sis-corpus-evaluate
description: "Advanced analyst tool for bulk research over many samples: evaluate a corpus with SIS, compare a baseline, find verdict or finding regressions, surface scan errors and coverage changes, and rank follow-up candidates. Use for release evaluation, detector calibration and regression spotting across a collection. Do not use to check a single file or attachment (use sis-scan or sis-ingest-gate), or merely to sync an index or hunt one known value."
compatibility: "Requires SIS CLI 0.71.0 or newer with directory scan JSON emission."
metadata:
  version: "0.3.2"
  runtime: "cli"
  role: "corpus-evaluation-engineer"
---

# SIS Corpus Evaluate

Run a reproducible corpus evaluation and preserve enough identity to compare it
with a baseline. A corpus label is an oracle claim to assess, not an unquestioned
truth source.

## Inputs

- corpus directory;
- output root and optional run identifier;
- optional prior SIS batch JSON report;
- optional deep mode requested explicitly;
- external ground-truth source and authority, when available.

## Procedure

1. Record SIS version, corpus path, run ID, mode, and timestamps.
2. Run one directory scan with JSON side output.
3. Preserve stdout, stderr, and raw batch JSON.
4. Record files considered, successful/failed entries, verdict distribution,
   coverage changes, and runtime data exposed by the report.
5. If a baseline is supplied, compare by stable path or digest and identify:
   - verdict label changes;
   - score deltas when both reports expose scores;
   - finding-kind additions/removals;
   - coverage and omission changes;
   - new scan failures or recoveries.
6. Rank regressions by operational impact and evidence authority.
7. Rank case-study candidates only after confirming novelty, provenance, correct
   driving signal, and benign-cousin behavior.
8. Emit the contracted files even when some corpus entries fail.

Run:

```bash
python3 scripts/evaluate_corpus.py CORPUS_DIR \
  --output-root reports/sis-corpus-evaluate \
  --baseline previous-batch-report.json
```

See [references/evaluation-method.md](references/evaluation-method.md) for
regression and candidate criteria.

## Version-guarded notes

- To record the same evaluation in a corpus index, `sis scan --index` exists from
  sis 0.71.0 and is opt-in; the evaluation helper does not use it.
- To cluster the evaluated batch afterwards, see the `sis corpus correlate` note in
  `sis-corpus-hunt`: zero clusters is not proof of no overlap, and from 0.71.0 a
  correlate that skipped everything fails non-zero (`--allow-skips` overrides).
- Gate comparisons on `verdict.label` (batch: `entries[].verdict_label`); `--fail-on`
  ranks Clean < Anomalous < Suspicious < Malicious in 0.71.0.

## Required output

Under `OUTPUT_ROOT/RUN_ID/`:

- `batch-report.json`;
- `sis.stdout.log` and `sis.stderr.log`;
- `summary.json` and `summary.md`;
- `hotspots.json`;
- `errors.json`;
- `regressions.json`;
- `case-study-candidates.md`.

Use [assets/evaluation-summary.md](assets/evaluation-summary.md) for manual work.

## Guardrails

- Batch entries carry `verdict_label`, `assurance_scope` and `coverage_withheld`, no
  findings. Anomalous = not fully examined (a coverage statement, not a threat);
  count it separately from Clean, Suspicious and Malicious, and never fold it into Clean.
- Never report a corpus as safe; report Clean as "nothing found in what was examined"
  plus the count of entries with incomplete coverage.
- Continue after per-entry failures when SIS produces a batch report.
- Do not call every feed sample malicious without checking oracle authority.
- A right verdict via the wrong signal is a defect, not a baseline to preserve.
- Test proposed FN fixes against benign cousins before recommending calibration.
- Never invent finding kinds or silently normalize changed kind names.
- Keep run identity and options with every comparison.
