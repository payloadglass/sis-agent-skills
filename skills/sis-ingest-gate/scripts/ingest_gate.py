#!/usr/bin/env python3
"""Gate an untrusted file before an agent ingests it: sis scan --profile ai-ingestion, then decide.

Requires sis 0.73.0 or newer. Fails closed: anything not positively benign-within-scope for the
AI-ingestion consumer is not a "proceed". Makes no network requests; nothing is uploaded.
Exit codes: 0 proceed-within-scope, 1 do-not-ingest (threat shown), 6 do-not-ingest-unattended
(can't tell; mirrors sis), 2 usage/version/missing input, 3 sis failed or the result was unusable.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import platform
import shutil
import subprocess
import sys
from pathlib import Path

MINIMUM = (0, 73, 0)  # compatibility.json: sis.ingest_gate_minimum
EXIT_PROCEED, EXIT_THREAT, EXIT_USAGE, EXIT_FAILED, EXIT_CANNOT_TELL = 0, 1, 2, 3, 6
MAX_FINDINGS = 25

# ---------------------------------------------------------------------------------------------
# FIELD ACCESS: the ONLY place that reads sis 0.73 outcome fields. Provisional names; finalise
# against the sis 0.73 report contract before relying on them (see references/outcome-contract.md).
# Sources: sis-contract-report/src/consumer_profile.rs (wire ids), design/20261124-verdict-pipeline.md
# 3.1/3.4/3.5 (outcome { kind, profile, code?, gaps[], basis }, exit 6), sis-core/src/model.rs (Finding).
# ---------------------------------------------------------------------------------------------
LLM_PROFILE = "prof:llm-ingestion"
KIND_THREAT, KIND_BENIGN, KIND_CANNOT_TELL = "threatshown", "benignwithinscope", "cannottell"


def _norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def read_outcome(report: dict) -> dict | None:
    """Return {kind, profile, code, gaps, basis, scope, coverage_omissions, findings} or None."""
    outcome = report.get("outcome")
    if not isinstance(outcome, dict):
        return None
    findings = report.get("findings") if isinstance(report.get("findings"), list) else []
    coverage = report.get("analysis_coverage") if isinstance(report.get("analysis_coverage"), dict) else {}
    return {
        "kind": _norm(outcome.get("kind")),
        "profile": outcome.get("profile"),
        "code": outcome.get("code"),
        "gaps": outcome.get("gaps") if isinstance(outcome.get("gaps"), list) else [],
        "basis": outcome.get("basis"),
        "scope": report.get("assurance_scope"),
        "coverage_state": coverage.get("state"),
        "coverage_omissions": coverage.get("omissions") if isinstance(coverage.get("omissions"), list) else [],
        "findings": [f for f in findings if isinstance(f, dict)],
    }
# ---------------------------------------------------------------------------------------------


def pick_wrapper(requested: str | None) -> str | None:
    """An OS-sandbox wrapper this helper can run as a shell script (sis-setup recipe, sis 0.72.0+)."""
    if requested:
        return requested
    if platform.system() == "Linux":
        for wrapper, tool in (("bwrap", "bwrap"), ("systemd", "systemd-run")):
            if shutil.which(tool):
                return wrapper
    return None  # macOS, podman, docker and Windows Sandbox need a person's choice: see the recipe


def run_sis(binary: str, source: Path, out: Path, mode: str, requested: str | None, label: str, args: list[str]):
    """Run one sis command (args use {input} and {output}), inside the OS-sandbox recipe when one is available.

    Returns (CompletedProcess | None, sandbox_info, output_dir, error). A wrapper that exists but cannot be
    configured or started is an error: never a silent fall-back to an unsandboxed run.
    """
    wrapper = None if mode == "off" else pick_wrapper(requested)
    if wrapper is None:
        if mode == "require":
            return None, None, out, "no automatable OS sandbox is available and --sandbox require was given"
        command = [binary] + [a.replace("{input}", str(source)).replace("{output}", str(out)) for a in args]
        info = {"used": False, "note": "no OS sandbox used: " + (
            "disabled by --sandbox off" if mode == "off" else "none available to automate here (see the sis-setup recipe)")}
        return subprocess.run(command, text=True, capture_output=True, check=False), info, out, None
    box = out / f"sandbox-{label}"
    box.mkdir(exist_ok=True)
    config = subprocess.run([binary, "sandbox", "config", "--for", wrapper, "--input", str(source),
                             "--output", str(box), "--", *args], text=True, capture_output=True, check=False)
    if config.returncode != 0:
        return None, None, box, f"sis sandbox config --for {wrapper} failed (exit {config.returncode}): {config.stderr.strip()[:300]}"
    script = out / f"sis-sandbox-{label}.sh"
    script.write_text(config.stdout, encoding="utf-8")
    header = [l for l in config.stdout.splitlines() if l.startswith("#")][:3]
    result = subprocess.run(["sh", str(script)], text=True, capture_output=True, check=False)
    # NOTE: sandbox-config headers state what the wrapper enforces and does NOT enforce; relay both.
    return result, {"used": True, "wrapper": wrapper, "header": header,
                    "note": "a limit on a parser bug, not a statement about the file"}, box, None


# sis 0.73 `sis extract --view` (crates/sis/src/cli.rs, Extract): the text a person sees, and the concealed text.
VIEW_HUMAN = ["extract", "{input}", "--view", "human-visible", "--for", "llm-ingestion"]
VIEW_HIDDEN = ["extract", "{input}", "--view", "hidden-only-diff", "--for", "llm-ingestion"]


def md_code(value: object) -> str:
    text = str(value).replace("\r", " ").replace("\n", " ")
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    return f"{fence}{text}{fence}"


def parse_version(text: str) -> tuple[int, int, int] | None:
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(x) for x in match.groups()) if match else None  # type: ignore[return-value]


def evidence_receipt(finding: dict) -> dict:
    """What was found, where, and by which rule: only fields the finding itself carries."""
    spans = [
        {"source": s.get("source"), "offset": s.get("offset"), "length": s.get("length")}
        for s in (finding.get("evidence") or []) if isinstance(s, dict)
    ][:5]
    return {
        "id": finding.get("id"),
        "rule": finding.get("kind"),
        "title": finding.get("title"),
        "severity": finding.get("severity"),
        "confidence": finding.get("confidence"),
        "objects": finding.get("objects"),
        "nested_member_path": finding.get("subgraph_path"),
        "evidence_spans": spans,
    }


def decide(exit_code: int, outcome: dict | None) -> tuple[str, str]:
    """Return (decision, reason). Fail closed on every disagreement."""
    if exit_code not in (0, 1, EXIT_CANNOT_TELL):
        return "stop", f"sis exited {exit_code}: the scan did not complete"
    if outcome is None:
        return "stop", "the report has no outcome field: this sis does not implement the ai-ingestion outcome"
    if outcome["profile"] != LLM_PROFILE:
        return "stop", f"the outcome was judged for {outcome['profile']!r}, not {LLM_PROFILE!r}"
    kind = outcome["kind"]
    if kind == KIND_THREAT:
        return "do-not-ingest", "sis shows a threat"
    if kind == KIND_CANNOT_TELL:
        if exit_code != EXIT_CANNOT_TELL:
            return "stop", f"outcome is can't-tell but sis exited {exit_code}, not {EXIT_CANNOT_TELL}"
        return "do-not-ingest-unattended", "sis could not settle the question"
    if kind == KIND_BENIGN:
        if exit_code != 0:
            return "stop", f"outcome is benign-within-scope but sis exited {exit_code}"
        return "proceed-within-scope", "benign within the examined scope for an AI-ingestion consumer"
    return "stop", f"unrecognised outcome kind {kind!r}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sandbox", choices=("auto", "require", "off"), default="auto",
                        help="auto: use an OS-sandbox wrapper when one is available; require: stop without one; off: never")
    parser.add_argument("--sandbox-wrapper", help="force a wrapper name for `sis sandbox config --for` (bwrap, systemd)")
    parser.add_argument("--sis-bin", default=os.environ.get("SIS_BIN", "sis"))
    args = parser.parse_args()

    source = args.input.resolve()
    if not source.is_file():
        print(f"input is not a local file: {source}", file=sys.stderr)
        return EXIT_USAGE
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)

    try:
        ver = subprocess.run([args.sis_bin, "--version"], text=True, capture_output=True, check=False)
    except OSError as exc:
        print(f"sis not runnable ({exc}). Use the sis-setup skill; nothing was scanned.", file=sys.stderr)
        return EXIT_USAGE
    version_text = (ver.stdout or ver.stderr).strip()
    version = parse_version(version_text)
    if version is None or version < MINIMUM:
        print(
            f"sis-ingest-gate needs sis 0.73.0 or newer; found {version_text!r}. "
            "Stopping: nothing was scanned and nothing may be treated as checked. "
            "Use sis-setup to update, or sis-scan for a general (non-ingestion) scan.",
            file=sys.stderr,
        )
        return EXIT_USAGE

    report_path = out / "report.json"
    scan_args = ["scan", "{input}", "--profile", "ai-ingestion", "--emit", "json={output}/report.json"]
    result, sandbox, box, error = run_sis(args.sis_bin, source, out, args.sandbox, args.sandbox_wrapper, "scan", scan_args)
    if error:
        print(f"stop: {error}. Nothing was scanned; nothing may be ingested.", file=sys.stderr)
        return EXIT_FAILED
    if box != out and (box / "report.json").exists():
        shutil.copyfile(box / "report.json", report_path)
    command = ["sis"] + scan_args
    (out / "sis.stdout.log").write_text(result.stdout, encoding="utf-8")
    (out / "sis.stderr.log").write_text(result.stderr, encoding="utf-8")

    report = None
    parse_error = None
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parse_error = str(exc)
    outcome = read_outcome(report) if isinstance(report, dict) else None
    decision, reason = decide(result.returncode, outcome)

    text_views = None
    if decision == "proceed-within-scope":
        # The ingestible output: only what a person would see; concealed text is reported separately.
        text_views = {}
        for name, view_args, fname in (("human_visible", VIEW_HUMAN, "ingestible-human-visible.txt"),
                                       ("hidden_only", VIEW_HIDDEN, "hidden-text-report.txt")):
            view, _, _, view_error = run_sis(args.sis_bin, source, out, args.sandbox, args.sandbox_wrapper, name, view_args)
            ok = view is not None and view.returncode == 0 and not view_error
            if ok:
                (out / fname).write_text(view.stdout, encoding="utf-8")
            text_views[name] = {"file": fname if ok else None, "exit_code": view.returncode if view else None,
                                "error": view_error}
        if not text_views["human_visible"]["file"]:
            decision, reason = "stop", "the outcome allows ingestion but the human-visible text view could not be produced"

    receipts = [evidence_receipt(f) for f in (outcome["findings"] if outcome else [])][:MAX_FINDINGS]
    residual = None
    if outcome and outcome["kind"] == KIND_CANNOT_TELL:
        residual = {
            "code": outcome["code"],
            "gaps": outcome["gaps"],
            "coverage_omissions": outcome["coverage_omissions"],
        }
    summary = {
        "input": str(source),
        "sis_version": version_text,
        "command": command,
        "sandbox": sandbox,
        "text_views": text_views,
        "sis_exit_code": result.returncode,
        "report_parse_error": parse_error,
        "decision": decision,
        "reason": reason,
        "outcome_kind": outcome["kind"] if outcome else None,
        "profile": outcome["profile"] if outcome else None,
        "scope": outcome["scope"] if outcome else None,
        "evidence": receipts if decision == "do-not-ingest" else [],
        "residual": residual,
    }
    (out / "decision.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# SIS ingest gate",
        "",
        f"- Input: {md_code(source)}",
        f"- SIS version: {md_code(version_text)}",
        f"- Decision: {md_code(decision)}",
        f"- Reason: {md_code(reason)}",
        f"- OS sandbox: {md_code(json.dumps(sandbox))}",
        f"- Profile: {md_code(summary['profile'] or 'unknown')}",
        f"- Scope: {md_code(json.dumps(summary['scope']) if summary['scope'] is not None else 'not stated')}",
        "",
    ]
    if decision == "do-not-ingest":
        lines += ["## Evidence", ""]
        for r in receipts:
            lines.append(f"- {md_code(r['rule'])} {md_code(r['title'])}: objects {md_code(r['objects'])}, "
                         f"member {md_code(r['nested_member_path'] or 'root')}, spans {md_code(r['evidence_spans'])}")
    if residual is not None:
        lines += ["## Not examined or not decided", "",
                  f"- Reason code: {md_code(residual['code'])}",
                  f"- Gaps: {md_code(json.dumps(residual['gaps']))}",
                  f"- Coverage omissions: {md_code(json.dumps(residual['coverage_omissions']))}",
                  "- Route this to a person, an OS sandbox or a stricter policy; do not ingest unattended."]
    if text_views:
        lines += ["## Ingestible text", "",
                  f"- Human-visible text: {md_code(text_views['human_visible']['file'] or 'not produced')}",
                  f"- Hidden text, reported separately and not for ingestion: {md_code(text_views['hidden_only']['file'] or 'not produced')}", ""]
    if decision == "stop":
        lines += ["Nothing may be ingested on this result."]
    (out / "decision.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{decision}: {reason}")
    return {"proceed-within-scope": EXIT_PROCEED, "do-not-ingest": EXIT_THREAT,
            "do-not-ingest-unattended": EXIT_CANNOT_TELL}.get(decision, EXIT_FAILED)


if __name__ == "__main__":
    raise SystemExit(main())
