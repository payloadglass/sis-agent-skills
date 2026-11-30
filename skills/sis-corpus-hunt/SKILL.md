---
name: sis-corpus-hunt
description: "Advanced analyst tool for bulk research over many samples: hunt an existing SIS corpus index for finding distributions, metadata, identities, coverage gaps or repeated embedded assets, find similar samples, locate a content digest, or extract an indexed asset. Do not use for a question about one file or attachment (use sis-scan or sis-ingest-gate), to build the index (sis-corpus-index), or to claim ground truth from corpus membership."
compatibility: "Requires SIS CLI 0.71.0 or newer with corpus query, occurrences, and optional extract surfaces."
metadata:
  version: "0.3.2"
  runtime: "cli"
  role: "threat-hunter"
---

# SIS Corpus Hunt

Query a pre-built SIS forensic index reproducibly. State the aggregation unit and
filters so counts cannot be mistaken for unique files or unique content.

## Typical questions

- Which finding kinds occur most often in this corpus?
- Which producer or creator families co-occur with a signal?
- Where does this content digest occur at any nesting depth?
- Which analysis capabilities are commonly omitted?
- Can an indexed nested asset be re-materialized for further scanning, under a supported materialization class?

## Procedure

1. Confirm corpus name and index path.
2. Check `sis corpus query --help` on the installed version.
3. Choose one evidence family and explicit grouping fields.
4. State filters, maximum depth, order, limit, and aggregation semantics.
5. Run with `--json` and preserve the query result unchanged.
6. Separate counts of items, occurrences, and distinct content.
7. For a content digest, use `occurrences`; use `extract` only when the installed
   CLI reports a supported materialization class and the output path is confined to the intended output directory.
8. Validate every cited finding kind directly from query or scan output.

The generic query wrapper is:

```bash
scripts/query_index.sh \
  --name corpus-name \
  --index /srv/indexes/corpus.sis.db \
  --family finding \
  --group kind,severity,confidence \
  --limit 100 \
  --output reports/sis-corpus-hunt/HUNT_ID/result.json
```

Use [references/query-recipes.md](references/query-recipes.md) for supported
query patterns and FN/FP discipline.

## Version-guarded notes

- `sis corpus extract NAME --index INDEX --location DIR --source KEY --asset-path PATH --out FILE`
  needs the corpus location as well as the indexed address.
- **Cross-sample clustering (`sis corpus correlate ...`).** In 0.71.0
  `correlate findings --input FILE` reads report-shaped or `{path, finding}`
  (`sis scan --format jsonl-findings`) input and exits non-zero ("nothing accepted:
  N read, 0 accepted, M skipped") when it skipped every record; `--allow-skips`
  accepts that and the skips must then be reported. (0.70.0 instead reported zero
  clusters for unrecognised input.) A zero-cluster result is not "nothing shared".
  Always state how many inputs were accepted and skipped.

## Required output

- exact command and SIS version;
- raw JSON query result;
- aggregation unit and filters;
- concise findings with counts and uncertainty;
- reproducible next pivots using [assets/hunt-report.md](assets/hunt-report.md).

## Guardrails

- Corpus membership is not sufficient ground truth.
- Malware feeds may contain lures, corrupt files, duplicates, or mislabels.
- Always test a proposed malicious discriminator against a benign cousin.
- Do not infer unique samples from occurrence counts.
- Do not extract or share bytes without explicit purpose and authorization.
- Never execute an extracted asset.
