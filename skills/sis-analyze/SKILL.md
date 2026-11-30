---
name: sis-analyze
description: "Investigate one suspicious file in depth: a default scan, then a justified deep scan, compared for verdict, findings and coverage, with analyst-ready artefacts. Use when a user wants a thorough look at a single suspicious PDF, Office document, HTML page, email or archive, parser-boundary or nested-content investigation, or asks what deep mode adds. Do not use for a quick \"is this safe to open\" check (use sis-scan), for deciding AI ingestion (use sis-ingest-gate), for an existing-report-only triage, or for many files."
compatibility: "Requires SIS CLI 0.71.0 or newer, Python 3.10+, and local filesystem access."
metadata:
  version: "0.3.2"
  runtime: "cli"
  role: "document-malware-analyst"
---

# SIS Analyze

Investigate one sample through reproducible default and deep scans. Preserve both
reports so differences can be attributed to analysis posture rather than memory.

## Inputs

- one local sample path;
- optional claimed password arguments supplied directly to SIS by the operator;
- optional case identifier and analyst context.

## Procedure

1. Record filename, size, SHA-256, and SIS version.
2. Run a default scan and preserve JSON.
3. Run a deep scan and preserve JSON.
4. Compare:
   - verdict label, score, and confidence;
   - finding kinds added or removed;
   - coverage state and omissions;
   - nested-member and asset-graph visibility;
   - detector failure or timeout changes.
5. Inspect the evidence and object/asset references for material new findings.
6. Identify competing hypotheses and state what evidence would distinguish them.
7. Recommend whether the sample is suitable for a regression fixture or case study.

Use the helper:

```bash
python3 scripts/analyze_sample.py SAMPLE \
  --output-dir reports/sis-analyze/SAMPLE_ID
```

See [references/analysis-method.md](references/analysis-method.md) for comparison
and escalation discipline.

## Required output

- `baseline-report.json` and `deep-report.json`;
- stdout/stderr logs for both runs;
- `analysis.json` with sample identity and structured deltas;
- `analysis.md` with evidence, constraints, hypotheses, and actions.

Use [assets/analysis-report.md](assets/analysis-report.md) for manual analysis.

## Sandboxing

Analysis here is static: `sis scan` does not execute the sample, but it parses
hostile bytes. For untrusted input, scan inside an OS sandbox with the recipe in
the `sis-setup` skill (sis 0.72.0 or newer; it calls `sis sandbox config --for
<wrapper>`). Never run `sis sandbox eval` outside an OS sandbox: it executes the
sample's JavaScript, and this skill never needs it.

## Guardrails

- Never execute or render the sample.
- Deep mode is not ground truth; it is a different analysis posture.
- Anomalous (sis 0.71 and 0.72) means not fully examined, not a threat. Compare omissions
  across postures: a default scan lists deep-only detectors as `detector_cost_excluded`,
  and deep may resolve them. Clean means nothing found in what sis examined, never
  safe; report what neither posture examined.
- A verdict change is a fact to explain, not proof that the higher label is right.
- Validate finding names from the reports or `sis explain format`; never invent them.
- Treat repeated projections of one signal as dependent evidence.
- Preserve partial results when one scan fails or times out.
- Do not add a regression baseline until the right signal and expected outcome are
  independently justified.
