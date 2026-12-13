#!/usr/bin/env python3
"""Exercise every bundled helper against a deterministic fake SIS CLI."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FAKE_SIS = r'''#!/usr/bin/env python3
import json
import pathlib
import sys

args = sys.argv[1:]
if args == ["--version"]:
    print("sis 0.6.6-smoke`\n## injected")
    raise SystemExit(0)
if args and args[0] == "scan":
    source = pathlib.Path(args[1])
    profile = next((args[i + 1] for i, a in enumerate(args) if a == "--analysis-profile"), None)
    deep = "--deep" in args or profile in ("deep", "strict")
    emit = next((item.split("=", 1)[1] for item in args if item.startswith("json=")), None)
    if not emit:
        raise SystemExit(2)
    if source.is_dir():
        # Shape of a real sis 0.73.0 batch report: counts-only summary, no top-level verdict,
        # per-entry verdict_label + assurance_scope, no findings.
        report = {
            "summary": {"total": 1, "critical": 0, "high": 1, "medium": 0, "low": 0, "info": 0},
            "entries": [
                {
                    "type": "entry",
                    "path": str(source / "a.pdf"),
                    "summary": {"total": 0},
                    "verdict_label": "Clean",
                    "ingest_risk_label": "none",
                    "assurance_scope": {"nodes_examined": 1, "coverage": "complete", "gaps": []},
                    "duration_ms": 10,
                },
                {
                    "type": "entry",
                    "path": "unread`\n## injected",
                    "summary": {"total": 0},
                    "verdict_label": "Anomalous",
                    "ingest_risk_label": "indeterminate",
                    "assurance_scope": {
                        "nodes_examined": 1,
                        "coverage": "partial",
                        "gaps": ["stream:decode_failed (3 omitted)"],
                    },
                    "duration_ms": 30,
                },
            ],
            "errors": [{"path": "failed.pdf", "error": "unreadable"}],
        }
    else:
        report = {
            "analysis_posture": {"posture_id": "analysis_posture-smoke-" + (profile or "default"),
                                 "scan_options_digest": "scan_options-smoke"},
            "structural_summary": {"deep_scan": deep},
            "scan_context_fingerprint": f"deep_scan={str(deep).lower()}",
            "scan_timeout_reached": False,
            "engine_version": "0.6.6-smoke",
            "verdict": {
                "label": "Suspicious" if deep else "Anomalous",
                "score": 0.7 if deep else 0.4,
                "confidence": "Strong",
            },
            "analysis_coverage": {
                "state": "complete" if deep else "partial",
                "omissions": []
                if deep
                else [{"capability_id": "detector.js_sandbox", "reason_id": "fast_excluded"}],
            },
            "findings": [
                {
                    "id": "f1",
                    "kind": "pdf:test`\n## injected",
                    "severity": "High" if deep else "Medium",
                    "confidence": "Strong",
                    "title": "title`\n## injected",
                    "objects": ["1 0 obj"],
                    "evidence": [],
                }
            ],
        }
        if deep:
            report["findings"].append(
                {
                    "id": "f2",
                    "kind": "js:test_deep",
                    "severity": "High",
                    "confidence": "Probable",
                    "title": "deep",
                    "objects": ["2 0 obj"],
                    "evidence": [],
                }
            )
    target = pathlib.Path(emit)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report), encoding="utf-8")
    raise SystemExit(0)
if args[:1] == ["explain"]:
    print("analysis posture: structural [explain-contract smoke]")
    print("  DID NOT LOOK: no runtime lane was exercised.")
    print("explained " + args[1] + " `\n## injected")
    raise SystemExit(0)
if args[:1] == ["assess"]:
    sample_bytes = pathlib.Path(args[1]).read_bytes()
    code = 5 if b"exit5" in sample_bytes else 0
    label = "indeterminate" if code == 5 else "none"
    if "--safe-text" in args:
        print("safe_text: " + args[args.index("--safe-text") + 1] + "/x.safe.txt")
        print("safe_text_removals: 0 applied / 0 flagged")
    print(json.dumps({
        "action": "allow_logged" if code == 5 else "allow",
        "label": label,
        "governance": {"release_decisions": [{"applies_to": "rag_index", "action": "quarantine"}]},
        "sensitivity_coverage": {"state": "partial", "gaps": ["detector_cost_excluded"]},
    }))
    raise SystemExit(code)
if args[:2] == ["corpus", "sync"]:
    print("synced 2 items")
    raise SystemExit(0)
if args[:2] == ["corpus", "status"]:
    print("items=2 occurrences=2 observations=3")
    raise SystemExit(0)
if args[:2] == ["corpus", "query"]:
    print(json.dumps({"unit": "distinct_items", "groups": [{"key": "pdf:test", "count": 1}]}))
    raise SystemExit(0)
if args[:1] == ["query"]:
    fmt = next((args[i + 1] for i, a in enumerate(args) if a == "--format"), "text")
    where = next((args[i + 1] for i, a in enumerate(args) if a == "--where"), None)
    if fmt not in ("json", "jsonl"):
        print("1 finding (text mode, see --format json for structure)")
        raise SystemExit(0)
    envelope = {
        "file": "sample`hostile.pdf",
        "query": args[1],
        "contract": {"language": 2, "result": 4},
        "result": [
            {
                "id": "f1",
                "kind": "pdf:test`\n## injected",
                "severity": "High",
                "confidence": "Strong",
            }
        ],
    }
    if where:
        envelope["excluded_unknown"] = 1
    print(json.dumps(envelope))
    raise SystemExit(0)
print(f"unsupported fake SIS invocation: {args}", file=sys.stderr)
raise SystemExit(2)
'''


def run(command: list[str], *, expected: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != expected:
        raise RuntimeError(
            f"command returned {result.returncode}, expected {expected}: {command}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def load(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise AssertionError(f"expected JSON object: {path}")
    return value


def assert_markdown_safe(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if "\n## injected\n" in text:
        raise AssertionError(f"untrusted report text escaped Markdown code quoting: {path}")


def check_setup_scripts(tmp: Path, fake_sis: Path) -> None:
    """Exercise sis-setup: version detection, checksum/attestation/contents refusals."""
    scripts = ROOT / "skills/sis-setup/scripts"
    check = scripts / "check_sis.sh"
    install = scripts / "install_verified.sh"
    work = tmp / "setup"
    work.mkdir()

    # --- check_sis.sh: fake binary reports 0.6.6-smoke
    old = run([str(check), "--sis-bin", str(fake_sis), "--minimum", "0.70.0"], expected=4)
    if "status=too_old" not in old.stdout:
        raise AssertionError("check_sis.sh did not report a too-old binary")
    run([str(check), "--sis-bin", str(fake_sis), "--minimum", "0.6.6"], expected=4)  # prerelease < release
    run([str(check), "--sis-bin", str(work / "nope")], expected=3)

    modern = work / "modern" / "sis"
    modern.parent.mkdir()
    modern.write_text("#!/bin/sh\necho 'sis 0.73.0'\n", encoding="utf-8")
    modern.chmod(0o755)
    run([str(check), "--sis-bin", str(modern), "--minimum", "0.72.0"])
    run([str(check), "--sis-bin", str(modern), "--minimum", "0.73.0"])
    run([str(check), "--sis-bin", str(modern), "--minimum", "0.74.0"], expected=4)
    garbled = work / "garbled" / "sis"
    garbled.parent.mkdir()
    garbled.write_text("#!/bin/sh\necho 'hello`\n## injected'\n", encoding="utf-8")
    garbled.chmod(0o755)
    run([str(check), "--sis-bin", str(garbled)], expected=5)

    # --- install_verified.sh with a synthetic archive
    def make_archive(name: str, members: dict[str, bytes]) -> Path:
        path = work / name
        with tarfile.open(path, "w:gz") as tar:
            for member, data in members.items():
                info = tarfile.TarInfo(member)
                info.size = len(data)
                info.mode = 0o755
                tar.addfile(info, io.BytesIO(data))
        return path

    def write_sums(archive: Path, digest: str | None = None, label: str = "good") -> Path:
        digest = digest or hashlib.sha256(archive.read_bytes()).hexdigest()
        sums = work / f"SHA256SUMS.{label}.{archive.name}"
        sums.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
        return sums

    good = make_archive(
        "sis-v9.9.9-test.tar.gz",
        {"sis": b"#!/bin/sh\necho 'sis 9.9.9'\n", "sis-cdr-worker": b"#!/bin/sh\n"},
    )
    good_sums = write_sums(good)

    # fake `gh` (passes / fails) and a tools-only PATH without gh
    tool_dir = work / "tools"
    tool_dir.mkdir()
    for tool in ("sha256sum", "shasum", "tar", "gzip", "awk", "grep", "cut", "tr", "basename", "head", "chmod", "mkdir", "cat", "sh", "bash", "env"):
        found = shutil.which(tool)
        if found:
            (tool_dir / tool).symlink_to(found)
    gh_dir = work / "gh-ok"
    gh_dir.mkdir()
    (gh_dir / "gh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (gh_dir / "gh").chmod(0o755)
    gh_bad = work / "gh-bad"
    gh_bad.mkdir()
    (gh_bad / "gh").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (gh_bad / "gh").chmod(0o755)

    def with_path(*dirs: Path) -> dict[str, str]:
        return {**os.environ, "PATH": os.pathsep.join(str(d) for d in dirs)}

    def run_install(archive: Path, sums: Path, dest: str, env: dict[str, str], *extra: str, expected: int):
        result = subprocess.run(
            [str(install), "--archive", str(archive), "--sums", str(sums), "--dest", str(work / dest), *extra],
            text=True, capture_output=True, check=False, env=env,
        )
        if result.returncode != expected:
            raise AssertionError(f"install_verified.sh {dest}: exit {result.returncode}, expected {expected}\n{result.stdout}\n{result.stderr}")
        return result

    ok = run_install(good, good_sums, "dest-ok", with_path(gh_dir, tool_dir), expected=0)
    if "attestation=verified" not in ok.stdout or not (work / "dest-ok/sis").is_file():
        raise AssertionError("verified install did not extract")
    run_install(good, good_sums, "dest-ok", with_path(gh_dir, tool_dir), expected=2)  # never overwrite
    run_install(good, write_sums(good, "0" * 64, "bad"), "dest-badsum", with_path(gh_dir, tool_dir), expected=10)
    other = work / "SHA256SUMS.other"
    other.write_text("0" * 64 + "  some-other-archive.tar.gz\n", encoding="utf-8")
    run_install(good, other, "dest-noline", with_path(gh_dir, tool_dir), expected=10)
    run_install(good, good_sums, "dest-badatt", with_path(gh_bad, tool_dir), expected=11)
    if (work / "dest-badatt").exists() or (work / "dest-badsum").exists():
        raise AssertionError("a refused archive was extracted")
    nogh = run_install(good, good_sums, "dest-nogh", with_path(tool_dir), expected=20)
    if "NOT verified" not in nogh.stderr or (work / "dest-nogh").exists():
        raise AssertionError("missing gh must be stated plainly and extract nothing")
    accepted = run_install(good, good_sums, "dest-accepted", with_path(tool_dir), "--accept-unattested", expected=0)
    if "attestation=not-verified" not in accepted.stdout:
        raise AssertionError("an unattested install must not be reported as verified")
    evil = make_archive("sis-v9.9.9-evil.tar.gz", {"sis": b"#!/bin/sh\n", "../escape": b"x"})
    run_install(evil, write_sums(evil), "dest-evil", with_path(gh_dir, tool_dir), expected=12)
    if (work / "escape").exists() or (work / "dest-evil").exists():
        raise AssertionError("an archive with an unexpected member was extracted")

FAKE_GATE_SIS = r'''#!/usr/bin/env python3
import json, os, pathlib, sys
args = sys.argv[1:]
mode = os.environ["FAKE_GATE_MODE"]
if args == ["--version"]:
    print("sis 0.72.1" if mode == "old" else "sis 0.73.0")
    raise SystemExit(0)
if args[:2] == ["sandbox", "config"]:
    if args[args.index("--for") + 1] != "bwrap":
        print("unknown wrapper", file=sys.stderr)
        raise SystemExit(2)
    i = args.index("--")
    inp = args[args.index("--input") + 1]; outd = args[args.index("--output") + 1]
    scan = [a.replace("{input}", inp).replace("{output}", outd) for a in args[i + 1:]]
    print("sis-sandbox-config/1 target=bwrap sis=0.73.0\n# Enforces: no network\n# Does NOT enforce: memory limits")
    print("exec " + " ".join("'" + x + "'" for x in [sys.argv[0]] + scan))
    raise SystemExit(0)
def _touch_original():
    # Simulates the file at the original path changing while sis runs.
    with open(os.environ["FAKE_GATE_SOURCE"], "ab") as handle:
        handle.write(b" tampered")
if args[0] == "extract":
    if mode == "mutate-late":
        _touch_original()
    assert "--view" in args and args[args.index("--for") + 1] == "llm-ingestion"
    print("visible text" if args[args.index("--view") + 1] == "human-visible" else "hidden text")
    raise SystemExit(0)
assert args[0] == "scan" and "--profile" in args and args[args.index("--profile") + 1] == "ai-ingestion"
if mode == "mutate-scan":
    _touch_original()
import hashlib
digest = hashlib.sha256(open(args[1], "rb").read()).hexdigest()
if mode == "sha-mismatch":
    digest = "0" * 64
emit = next(a.split("=", 1)[1] for a in args if a.startswith("json="))
if mode == "noreport":
    raise SystemExit(0)
profile = "prof:unknown" if mode == "wrong-profile" else "prof:llm-ingestion"
kind = {"threat": "threat_shown", "cannot": "cannot_tell"}.get(mode, "benign_within_scope")
report = {"findings": [{"id": "f1", "kind": "hidden`\n## injected", "title": "t", "severity": "High",
                        "objects": ["4 0 obj"], "subgraph_path": "zip>doc.pdf",
                        "evidence": [{"source": "File", "offset": 10, "length": 5}]}],
          "assurance_scope": {"coverage": "partial" if mode == "cannot" else "complete"},
          "analysis_coverage": {"state": "partial", "omissions": [{"reason_id": "budget_exhausted"}]}}
report["input_sha256"] = digest
if kind and mode != "no-outcome":
    entry = {"kind": kind, "profile": profile, "gaps": [], "basis": "evidence"}
    if mode == "cannot":
        entry["code"] = "budget_or_time_stop"
    # sis 0.73.0 shape: one entry per consumer profile under outcomes.outcomes, plus selected_profile.
    report["outcomes"] = {"selected_profile": profile, "outcomes": [
        {"kind": "benign_within_scope", "profile": "prof:human-reader", "gaps": [], "basis": "evidence"},
        entry,
        {"kind": "benign_within_scope", "profile": "prof:unknown", "gaps": [], "basis": "evidence"}]}
pathlib.Path(emit).write_text(json.dumps(report))
# Like the real sis: can't-tell and a shown threat exit non-zero only when --fail-on is given.
gated = "--fail-on" in args and args[args.index("--fail-on") + 1] == "anomalous"
raise SystemExit({"cannot": 6 if gated else 0, "mismatch": 6 if gated else 0, "threat": 1 if gated else 0}.get(mode, 0))
'''


def check_ingest_gate(tmp: Path) -> None:
    """Each outcome maps to one decision and exit code; every disagreement fails closed."""
    binary = tmp / "gate-bin" / "sis"
    binary.parent.mkdir()
    binary.write_text(FAKE_GATE_SIS, encoding="utf-8")
    binary.chmod(0o755)
    sample = tmp / "gate-sample.pdf"
    sample.write_bytes(b"sample")
    helper = str(ROOT / "skills/sis-ingest-gate/scripts/ingest_gate.py")
    cases = [("benign", 0, "proceed-within-scope"), ("threat", 0, "do-not-ingest"),
             ("cannot", 0, "do-not-ingest-unattended"), ("old", 2, None), ("no-outcome", 3, "stop"),
             ("mismatch", 3, "stop"), ("wrong-profile", 3, "stop"), ("sha-mismatch", 3, "stop"),
             ("mutate-scan", 3, "stop"), ("mutate-late", 3, "stop")]
    for mode, _, decision in cases:
        sandbox_args = [] if mode == "benign" else ["--sandbox", "off"]
        if mode == "benign":
            sandbox_args = ["--sandbox", "require", "--sandbox-wrapper", "bwrap"]
        expected_exit = {"benign": 0, "threat": 1, "cannot": 6, "old": 2}.get(mode, 3)
        out = tmp / f"gate-{mode}"
        sample.write_bytes(b"sample")
        env = dict(os.environ, FAKE_GATE_MODE=mode, FAKE_GATE_SOURCE=str(sample))
        result = subprocess.run([sys.executable, helper, str(sample), "--output-dir", str(out), "--sis-bin", str(binary), *sandbox_args],
                                text=True, capture_output=True, check=False, env=env)
        if result.returncode != expected_exit:
            raise AssertionError(f"ingest gate {mode}: exit {result.returncode}, expected {expected_exit}\n{result.stderr}")
        if mode == "old":
            if "0.73.0 or newer" not in result.stderr or (out / "report.json").exists():
                raise AssertionError("ingest gate must stop with a clear message on an older sis, without scanning")
            continue
        if load(out / "decision.json")["decision"] != decision:
            raise AssertionError(f"ingest gate {mode}: wrong decision")
        if mode.startswith("mutate") and (any((out / n).exists() for n in ("ingestible-human-visible.txt", "hidden-text-report.txt"))
                                          or "changed" not in load(out / "decision.json")["reason"]):
            raise AssertionError(f"ingest gate {mode}: must refuse on a changed input and offer no text")
        if mode == "cannot" and "--fail-on" not in load(out / "decision.json")["command"]:
            raise AssertionError("ingest gate must pass --fail-on anomalous so can't-tell exits 6")
        assert_markdown_safe(out / "decision.md")
    sandboxed = load(tmp / "gate-benign/decision.json")["sandbox"]
    if not sandboxed["used"] or "Does NOT enforce" not in " ".join(sandboxed["header"]):
        raise AssertionError("ingest gate did not run through the sandbox recipe or lost its header")
    if (tmp / "gate-benign/ingestible-human-visible.txt").read_text().strip() != "visible text":
        raise AssertionError("ingest gate did not offer the human-visible text when ingestion is allowed")
    if (tmp / "gate-threat/ingestible-human-visible.txt").exists():
        raise AssertionError("ingest gate offered ingestible text without an allowing outcome")
    # A reused output directory must not leak the earlier run's report or ingestible text.
    reuse = tmp / "gate-reuse"
    for mode, expected in (("benign", 0), ("threat", 1), ("noreport", 3)):
        sample.write_bytes(b"sample")
        again = subprocess.run([sys.executable, helper, str(sample), "--output-dir", str(reuse), "--sis-bin", str(binary),
                                "--sandbox", "off"], text=True, capture_output=True, check=False,
                               env=dict(os.environ, FAKE_GATE_MODE=mode, FAKE_GATE_SOURCE=str(sample)))
        if again.returncode != expected:
            raise AssertionError(f"ingest gate reuse {mode}: exit {again.returncode}, expected {expected}\n{again.stderr}")
        if mode != "benign" and any((reuse / n).exists() for n in ("ingestible-human-visible.txt", "hidden-text-report.txt")):
            raise AssertionError(f"ingest gate left a stale ingestible file after a {mode} run")
        if mode == "noreport" and load(reuse / "decision.json")["decision"] != "stop":
            raise AssertionError("ingest gate used a stale report.json when the scan wrote none")
    # A directory the helper did not create, and an input inside the output directory, are refused untouched.
    foreign = tmp / "gate-foreign"
    (foreign / "sandbox-notes").mkdir(parents=True)
    (foreign / "report.json").write_text("mine")
    for victim_args in ([str(sample), "--output-dir", str(foreign)], [str(foreign / "report.json"), "--output-dir", str(foreign)]):
        denied = subprocess.run([sys.executable, helper, *victim_args, "--sis-bin", str(binary)], text=True,
                                capture_output=True, check=False, env=dict(os.environ, FAKE_GATE_MODE="benign", FAKE_GATE_SOURCE=str(sample)))
        if denied.returncode != 2 or (foreign / "report.json").read_text() != "mine" or not (foreign / "sandbox-notes").is_dir():
            raise AssertionError("ingest gate cleared or used a directory it does not own")
    # An early refusal (sis missing) must also clear the earlier run's output.
    sample.write_bytes(b"sample")
    early = subprocess.run([sys.executable, helper, str(sample), "--output-dir", str(reuse), "--sis-bin", str(tmp / "no-such-sis")],
                           text=True, capture_output=True, check=False)
    if early.returncode != 2 or any((reuse / n).exists() for n in ("decision.json", "report.json", "ingestible-human-visible.txt")):
        raise AssertionError("an early refusal left the previous run's decision or text in the output directory")
    refused = subprocess.run([sys.executable, helper, str(sample), "--output-dir", str(tmp / "gate-none"),
                              "--sis-bin", str(binary), "--sandbox", "require", "--sandbox-wrapper", "nonesuch"],
                             text=True, capture_output=True, check=False,
                             env=dict(os.environ, FAKE_GATE_MODE="benign", FAKE_GATE_SOURCE=str(sample)))
    if refused.returncode != 3 or "Nothing was scanned" not in refused.stderr:
        raise AssertionError("a wrapper that cannot be configured must stop, not fall back to an unsandboxed scan")
    if not load(tmp / "gate-threat/decision.json")["evidence"][0]["nested_member_path"]:
        raise AssertionError("ingest gate dropped the nested member path from the evidence")
    if not load(tmp / "gate-cannot/decision.json")["residual"]["coverage_omissions"]:
        raise AssertionError("ingest gate dropped the residual (what was not examined)")


def self_test_batch_summaries() -> None:
    """Degenerate batch reports must read as unknown or incomplete, never crash or read Clean."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_scan", ROOT / "skills/sis-scan/scripts/run_scan.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    empty = {"entries": [], "errors": [{"path": "x.pdf", "error": "unreadable"}]}
    if module.verdict_summary(empty)[0] is not None or "1 failed" not in module.coverage_summary(empty)[0]:
        raise AssertionError("an all-errors batch must have no verdict and incomplete coverage")
    unlabeled = {"entries": [{"path": "a", "verdict_label": "Clean", "assurance_scope": {"coverage": "complete"}},
                             {"path": "b", "assurance_scope": {"coverage": "complete"}}], "errors": []}
    if module.verdict_summary(unlabeled)[0] != "unknown" or not module.coverage_summary(unlabeled)[0].startswith("incomplete"):
        raise AssertionError("an entry without a verdict label must read as unknown and incomplete")


def main() -> int:
    self_test_batch_summaries()
    with tempfile.TemporaryDirectory(prefix="sis-agent-skills-") as tmp_raw:
        tmp = Path(tmp_raw)
        binary = tmp / "bin" / "sis"
        binary.parent.mkdir()
        binary.write_text(FAKE_SIS, encoding="utf-8")
        binary.chmod(0o755)

        check_setup_scripts(tmp, binary)
        check_ingest_gate(tmp)

        sample = tmp / "sample`hostile.pdf"
        sample.write_bytes(b"sample")
        corpus = tmp / "corpus"
        corpus.mkdir()
        (corpus / "a.pdf").write_bytes(b"a")
        (corpus / "b.pdf").write_bytes(b"b")
        output = tmp / "output"
        output.mkdir()

        run([
            sys.executable,
            str(ROOT / "skills/sis-scan/scripts/run_scan.py"),
            str(sample),
            "--output-dir",
            str(output / "scan"),
            "--sis-bin",
            str(binary),
        ])
        run([
            sys.executable,
            str(ROOT / "skills/sis-scan/scripts/analyze_sample.py"),
            str(sample),
            "--output-dir",
            str(output / "analyze"),
            "--sis-bin",
            str(binary),
        ])
        modern_binary = tmp / "modern" / "sis"
        modern_binary.parent.mkdir()
        modern_binary.write_text(
            FAKE_SIS.replace('print("sis 0.6.6-smoke`\\n## injected")', 'print("sis 0.73.0")'),
            encoding="utf-8",
        )
        modern_binary.chmod(0o755)
        run([
            sys.executable,
            str(ROOT / "skills/sis-investigate/scripts/run_query.py"),
            "findings.high",
            str(sample),
            "--where",
            "confidence == 'Strong'",
            "--output-dir",
            str(output / "query"),
            "--sis-bin",
            str(modern_binary),
        ])
        old_binary = tmp / "old" / "sis"
        old_binary.parent.mkdir()
        old_binary.write_text(
            "#!/usr/bin/env python3\nimport sys\n"
            "if sys.argv[1:] == ['--version']:\n    print('sis 0.72.1')\n    raise SystemExit(0)\n"
            "print('error: unexpected argument', file=sys.stderr)\nraise SystemExit(2)\n",
            encoding="utf-8",
        )
        old_binary.chmod(0o755)
        run([
            sys.executable,
            str(ROOT / "skills/sis-investigate/scripts/run_query.py"),
            "findings",
            str(sample),
            "--output-dir",
            str(output / "query-old"),
            "--sis-bin",
            str(old_binary),
        ], expected=2)
        if load(output / "query-old/query-summary.json")["status"] != "unsupported_sis_version":
            raise AssertionError("query helper ran against a sis build older than 0.73.0")
        run([
            str(ROOT / "skills/sis-corpus/scripts/sync_index.sh"),
            "--name",
            "test` corpus",
            "--location",
            str(corpus),
            "--index",
            str(tmp / "index/test db.sis"),
            "--jobs",
            "2",
            "--output-dir",
            str(output / "index out"),
            "--sis-bin",
            str(binary),
        ])
        run([
            str(ROOT / "skills/sis-corpus/scripts/query_index.sh"),
            "--name",
            "test",
            "--index",
            str(tmp / "index/test db.sis"),
            "--family",
            "finding",
            "--group",
            "kind",
            "--value",
            "ACME O'Reilly",
            "--output",
            str(output / "hunt/result.json"),
            "--sis-bin",
            str(binary),
        ])
        run([
            sys.executable,
            str(ROOT / "skills/sis-corpus/scripts/evaluate_corpus.py"),
            str(corpus),
            "--output-root",
            str(output / "evaluate"),
            "--run-id",
            "run1",
            "--sis-bin",
            str(binary),
        ])

        if load(output / "analyze/analysis.json")["deep"]["finding_count"] != 2:
            raise AssertionError("deep finding count was not preserved")
        if load(output / "index out/index-run.json")["sync_command"][1:3] != ["corpus", "sync"]:
            raise AssertionError("index command was not preserved as an argv array")
        hunt = load(output / "hunt/result.command.json")
        if hunt["value"] != "ACME O'Reilly" or hunt["command"][0] != str(binary):
            raise AssertionError("hunt metadata lost command arguments")
        if load(output / "evaluate/run1/summary.json")["files_scanned"] != 2:
            raise AssertionError("batch entries were not counted")
        if load(output / "evaluate/run1/summary.json")["verdict_distribution"] != {"Anomalous": 1, "Clean": 1}:
            raise AssertionError("batch verdict labels were not read from entries[].verdict_label")
        if "Anomalous" not in (output / "evaluate/run1/case-study-candidates.md").read_text(encoding="utf-8"):
            raise AssertionError("an Anomalous (not fully examined) entry was not surfaced as a candidate")
        run([
            sys.executable,
            str(ROOT / "skills/sis-scan/scripts/run_scan.py"),
            str(corpus),
            "--output-dir",
            str(output / "scan-batch"),
            "--fail-on",
            "anomalous",
            "--sis-bin",
            str(binary),
        ])
        batch_summary = load(output / "scan-batch/scan-summary.json")
        if batch_summary["verdict"] != "Anomalous" or "1 failed" not in str(batch_summary["coverage_state"]):
            raise AssertionError("batch scan summary did not report the worst label, partial entries and failed files")
        if batch_summary["findings_count"] != 1 or batch_summary["omission_count"] != 2:
            raise AssertionError("batch scan summary lost summary.total or per-entry coverage gaps")

        query_summary = load(output / "query/query-summary.json")
        if query_summary["exit_code"] != 0 or query_summary["excluded_unknown"] != 1:
            raise AssertionError("query helper lost excluded_unknown accounting")
        if load(output / "query/query-result.json")["result"][0]["kind"] != "pdf:test`\n## injected":
            raise AssertionError("query helper did not preserve the raw result verbatim")

        # sis-scan: posture and limits are explicit and the posture is read back from the report.
        run([
            sys.executable,
            str(ROOT / "skills/sis-scan/scripts/run_scan.py"),
            str(sample),
            "--output-dir",
            str(output / "scan-deep"),
            "--analysis-profile",
            "deep",
            "--max-decode-bytes",
            "1048576",
            "--timeout-per-file",
            "30",
            "--fail-on-axis",
            "ingest-unsafe",
            "--sis-bin",
            str(binary),
        ])
        deep_summary = load(output / "scan-deep/scan-summary.json")
        deep_command = deep_summary["command"]
        for expected in ("--analysis-profile", "deep", "--max-decode-bytes", "1048576", "--timeout-per-file", "30",
                         "--max-recursion-depth", "64", "--max-total-decoded-bytes", "268435456",
                         "--fail-on-axis", "ingest-unsafe"):
            if expected not in deep_command:
                raise AssertionError(f"scan helper did not pass {expected}")
        if deep_summary["recorded_posture"]["posture_id"] != "analysis_posture-smoke-deep" or deep_summary["recorded_posture"]["deep_scan"] is not True:
            raise AssertionError("scan helper did not record the posture from the report")
        default_command = load(output / "scan/scan-summary.json")["command"]
        if default_command[default_command.index("--analysis-profile") + 1] != "standard":
            raise AssertionError("scan helper default analysis profile is not standard")

        # sis-investigate: explain helper, with the runtime-executing surface refused by default.
        run([
            sys.executable,
            str(ROOT / "skills/sis-investigate/scripts/run_explain.py"),
            "verdict",
            "--from-report",
            str(output / "scan/report.json"),
            "--output-dir",
            str(output / "explain"),
            "--sis-bin",
            str(modern_binary),
        ])
        if "DID NOT LOOK" not in " ".join(load(output / "explain/explain-summary.json")["posture_lines"]):
            raise AssertionError("explain helper lost the posture lines")
        refused = run([
            sys.executable,
            str(ROOT / "skills/sis-investigate/scripts/run_explain.py"),
            "claim",
            str(sample),
            "pdf:test",
            "--output-dir",
            str(output / "explain-claim"),
            "--sis-bin",
            str(modern_binary),
        ], expected=2)
        if load(output / "explain-claim/explain-summary.json")["status"] != "refused_needs_runtime_approval":
            raise AssertionError("explain claim ran without runtime approval")
        run([
            sys.executable,
            str(ROOT / "skills/sis-investigate/scripts/run_explain.py"),
            "graph",
            str(sample),
            "--dynamic-analysis-policy",
            "sandboxed",
            "--output-dir",
            str(output / "explain-graph"),
            "--sis-bin",
            str(modern_binary),
        ], expected=2)

        # sis-assess: exit 5 is indeterminate and never a pass; safe-text must go to a quarantine path.
        assess_ok = tmp / "assess" / "ok.pdf"
        assess_ok.parent.mkdir()
        assess_ok.write_bytes(b"fine")
        assess_five = tmp / "assess" / "five.pdf"
        assess_five.write_bytes(b"exit5")
        run([
            sys.executable,
            str(ROOT / "skills/sis-assess/scripts/run_assess.py"),
            str(assess_ok),
            "--output-dir",
            str(output / "assess-ok"),
            "--safe-text-dir",
            str(tmp / "quarantine"),
            "--sis-bin",
            str(modern_binary),
        ])
        ok_summary = load(output / "assess-ok/assess-summary.json")
        if ok_summary["label"] != "none" or ok_summary["injection_axis_clear"] is not True:
            raise AssertionError("assess helper did not read the label after a safe-text preamble")
        if ok_summary["ingest_destination_decisions"] != {"rag_index": "quarantine"}:
            raise AssertionError("assess helper hid a governance quarantine decision")
        run([
            sys.executable,
            str(ROOT / "skills/sis-assess/scripts/run_assess.py"),
            str(assess_five),
            "--output-dir",
            str(output / "assess-five"),
            "--sis-bin",
            str(modern_binary),
        ], expected=5)
        five_summary = load(output / "assess-five/assess-summary.json")
        if five_summary["injection_axis_clear"] is not False or five_summary["exit_code"] != 5:
            raise AssertionError("assess helper treated exit 5 (indeterminate) as clear")
        if "NOT safe" not in five_summary["exit_meaning"]:
            raise AssertionError("assess helper did not say exit 5 is not safe")
        inside = run([
            sys.executable,
            str(ROOT / "skills/sis-assess/scripts/run_assess.py"),
            str(assess_ok),
            "--output-dir",
            str(output / "assess-inside"),
            "--safe-text-dir",
            str(assess_ok.parent / "derived"),
            "--sis-bin",
            str(modern_binary),
        ], expected=2)
        if (assess_ok.parent / "derived").exists():
            raise AssertionError("assess helper created a safe-text directory beside the sample")

        # Contract drift check against a fake binary with controlled help output.
        help_fake = tmp / "helpbin" / "sis"
        help_fake.parent.mkdir()
        help_fake.write_text(
            "#!/usr/bin/env python3\nimport sys\na = sys.argv[1:]\n"
            "if a == ['--version']:\n    print('sis 9.9.9'); raise SystemExit(0)\n"
            "if a == ['--help']:\n    print('Commands:\\n  scan  Scan\\n  explain  Explain\\n\\nOptions:\\n  -V, --version'); raise SystemExit(0)\n"
            "if a == ['scan', '--help']:\n    print('Options:\\n  --emit <KIND=PATH>\\n  --analysis-profile <P> [possible values: quick, deep]'); raise SystemExit(0)\n"
            "if a == ['explain', '--help']:\n    print('Commands:\\n  format  Format\\n'); raise SystemExit(0)\n"
            "if a == ['explain', 'format', '--help']:\n    print('Options:\\n  --json'); raise SystemExit(0)\n"
            "raise SystemExit(2)\n",
            encoding="utf-8",
        )
        help_fake.chmod(0o755)
        compat_ok = tmp / "compat-ok.json"
        compat_ok.write_text(json.dumps({"sis": {"tested_contract": [
            "sis --version",
            "sis scan INPUT --emit json=PATH",
            "sis scan INPUT --analysis-profile quick|deep",
            "sis explain format FORMAT --json",
        ]}}), encoding="utf-8")
        drift_script = ROOT / "scripts/check_contract_drift.py"
        run([sys.executable, str(drift_script), "--sis-bin", str(help_fake), "--compat", str(compat_ok)])
        for drifted in (
            "sis explain-format FORMAT --json",
            "sis scan INPUT --contract-version",
            "sis scan INPUT --analysis-profile quick|strict",
            "sis sandbox config --for bwrap",
        ):
            compat_bad = tmp / "compat-bad.json"
            compat_bad.write_text(json.dumps({"sis": {"tested_contract": [drifted]}}), encoding="utf-8")
            result = run([sys.executable, str(drift_script), "--sis-bin", str(help_fake), "--compat", str(compat_bad)], expected=1)
            if "DRIFT" not in result.stderr:
                raise AssertionError(f"drift check missed: {drifted}")

        for path in [
            output / "scan/scan-summary.md",
            output / "scan-batch/scan-summary.md",
            output / "analyze/analysis.md",
            output / "query/query-summary.md",
            output / "scan-deep/scan-summary.md",
            output / "explain/explain-summary.md",
            output / "assess-ok/assess-summary.md",
            output / "index out/index-run.md",
            output / "evaluate/run1/summary.md",
        ]:
            assert_markdown_safe(path)

        missing = run([
            sys.executable,
            str(ROOT / "skills/sis-scan/scripts/run_scan.py"),
            str(sample),
            "--output-dir",
            str(output / "missing"),
            "--sis-bin",
            str(tmp / "missing-sis"),
        ], expected=2)
        if "Traceback" in missing.stderr:
            raise AssertionError("missing CLI produced a Python traceback")

    print("smoke-tested the SIS Agent Skills helpers and the contract drift check")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
