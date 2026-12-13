#!/usr/bin/env python3
"""Validate the SIS Agent Skills package using only the Python standard library."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "sis-ingest-gate",
    "sis-setup",
    "sis-scan",
    "sis-investigate",
    "sis-assess",
    "sis-corpus",
}
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def fail(message: str) -> None:
    raise ValueError(message)


def parse_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        fail(f"{path}: missing YAML frontmatter")
    try:
        _, raw, body = text.split("---\n", 2)
    except ValueError as exc:
        fail(f"{path}: malformed YAML frontmatter: {exc}")
    meta: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip() or line.startswith(" "):
            continue
        if ":" not in line:
            fail(f"{path}: malformed frontmatter line: {line!r}")
        key, value = line.split(":", 1)
        value = value.strip().strip('"').strip("'")
        meta[key.strip()] = value
    return meta, body


def validate_links(path: Path, body: str) -> None:
    for target in LINK_RE.findall(body):
        target = target.split("#", 1)[0]
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (path.parent / target).resolve()
        try:
            resolved.relative_to(path.parent.parent.resolve())
        except ValueError:
            fail(f"{path}: link escapes the skill directory: {target}")
        if not resolved.exists():
            fail(f"{path}: missing linked file: {target}")


def main() -> int:
    skills_root = ROOT / "skills"
    actual = {p.name for p in skills_root.iterdir() if p.is_dir()}
    if actual != EXPECTED:
        fail(f"skill set mismatch: expected {sorted(EXPECTED)}, got {sorted(actual)}")

    for skill in sorted(EXPECTED):
        skill_dir = skills_root / skill
        entry = skill_dir / "SKILL.md"
        if not entry.is_file():
            fail(f"{skill}: missing SKILL.md")
        if (skill_dir / "SKILLS.md").exists():
            fail(f"{skill}: non-standard SKILLS.md present")
        meta, body = parse_frontmatter(entry)
        if meta.get("name") != skill:
            fail(f"{entry}: frontmatter name must equal directory name")
        if not NAME_RE.fullmatch(skill) or len(skill) > 64:
            fail(f"{entry}: invalid skill name")
        description = meta.get("description", "")
        if not description or len(description) > 1024:
            fail(f"{entry}: description must be 1..1024 characters")
        compatibility_text = meta.get("compatibility", "")
        if len(compatibility_text) > 500:
            fail(f"{entry}: compatibility must be at most 500 characters")
        if len(body.splitlines()) > 500:
            fail(f"{entry}: SKILL.md body exceeds the recommended 500-line limit")
        if not body.strip():
            fail(f"{entry}: empty skill body")
        validate_links(entry, body)
        scripts = skill_dir / "scripts"
        if scripts.exists():
            for script in scripts.iterdir():
                if script.is_file() and not os.access(script, os.X_OK):
                    fail(f"{script}: helper script is not executable")

    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    if set(manifest.get("skills", [])) != EXPECTED:
        fail("manifest.json does not list exactly the normalized skills")

    compatibility = json.loads((ROOT / "compatibility.json").read_text(encoding="utf-8"))
    if compatibility.get("runtime_option") != "cli-only":
        fail("compatibility.json must declare the CLI-only runtime option")
    if compatibility.get("pack_version") != manifest.get("version"):
        fail("manifest and compatibility pack versions differ")
    minimum = compatibility.get("sis", {}).get("minimum")
    if minimum != "0.73.0":
        fail("CLI pack must declare SIS 0.73.0 as its minimum supported version")
    if "skill_minimums" in compatibility.get("sis", {}):
        fail("v0.3.0 has a single pack minimum; skill_minimums is not used")
    if compatibility.get("network", {}).get("telemetry") is not False:
        fail("compatibility.json must declare telemetry false")
    # Each SKILL.md states the minimum that compatibility.json declares for it.
    gate_minimum = compatibility.get("sis", {}).get("ingest_gate_minimum")
    if gate_minimum != "0.73.0":
        fail("compatibility.json must record sis.ingest_gate_minimum 0.73.0 for sis-ingest-gate")
    gate_text = (skills_root / "sis-ingest-gate/SKILL.md").read_text(encoding="utf-8")
    if f"SIS CLI {gate_minimum} or newer" not in gate_text:
        fail(f"sis-ingest-gate: SKILL.md compatibility does not state SIS CLI {gate_minimum} or newer")
    if "(0, 73, 0)" not in (skills_root / "sis-ingest-gate/scripts/ingest_gate.py").read_text(encoding="utf-8"):
        fail("sis-ingest-gate helper minimum differs from compatibility.json")
    for skill in sorted(EXPECTED - {"sis-setup", "sis-ingest-gate"}):
        required = minimum
        text = (skills_root / skill / "SKILL.md").read_text(encoding="utf-8")
        if f"SIS CLI {required} or newer" not in text:
            fail(f"{skill}: SKILL.md compatibility does not state SIS CLI {required} or newer")
    check_script = (skills_root / "sis-setup/scripts/check_sis.sh").read_text(encoding="utf-8")
    if f'minimum="{minimum}"' not in check_script:
        fail("sis-setup check_sis.sh default minimum differs from compatibility.json")
    for forbidden in ("curl", "wget", "Invoke-WebRequest"):
        for script in (skills_root / "sis-setup/scripts").iterdir():
            if forbidden in script.read_text(encoding="utf-8"):
                fail(f"{script}: setup helpers must not download; found {forbidden!r}")

    # The safety rules are one document, copied into every skill so that each ZIP is self-contained.
    safety_copies = {skill: (skills_root / skill / "references/safety.md") for skill in sorted(EXPECTED)}
    for skill, path in safety_copies.items():
        if not path.is_file():
            fail(f"{skill}: missing references/safety.md")
    if len({path.read_bytes() for path in safety_copies.values()}) != 1:
        fail("references/safety.md differs between skills; they must be identical")
    for skill in sorted(EXPECTED):
        if "references/safety.md" not in (skills_root / skill / "SKILL.md").read_text(encoding="utf-8"):
            fail(f"{skill}: SKILL.md does not link references/safety.md")

    marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    plugins = marketplace.get("plugins", [])
    if len(plugins) != 1:
        fail("marketplace must expose one unambiguous SIS skill bundle")
    listed = {Path(p).name for p in plugins[0].get("skills", [])}
    if listed != EXPECTED:
        fail("marketplace skill list does not match the pack")
    plugin = plugins[0]
    if plugin.get("source") != "./" or plugin.get("strict") is not True:
        fail("marketplace must expose the repository root as a strict=true plugin (plugin.json exists)")
    claude_manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    portable_manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    for key in ("name", "version", "description"):
        if not claude_manifest.get(key) == plugin.get(key) == portable_manifest.get(key):
            fail(f"plugin manifests and marketplace entry disagree on {key}")
    if claude_manifest["version"] != manifest.get("version"):
        fail("plugin.json version differs from manifest.json")
    if not (ROOT / "LICENSE").is_file():
        fail("missing LICENSE")

    cases = json.loads((ROOT / "evals/trigger-cases.json").read_text(encoding="utf-8"))
    for skill in EXPECTED:
        outcomes = {case.get("should_trigger") for case in cases if case.get("skill") == skill}
        if outcomes != {True, False}:
            fail(f"{skill}: trigger evals require at least one positive and one negative case")

    workflow = ROOT / ".github/workflows/release.yml"
    if not workflow.is_file():
        fail("missing mirror-ready release workflow")
    for helper in ("build_release.py", "smoke_test.py", "validate_pack.py", "check_contract_drift.py"):
        path = ROOT / "scripts" / helper
        if not path.is_file() or not os.access(path, os.X_OK):
            fail(f"missing executable pack helper: scripts/{helper}")

    # Contract drift against a real sis binary, when one is given (SIS_BIN).
    if os.environ.get("SIS_BIN"):
        drift = subprocess.run(
            [sys.executable, "-I", str(ROOT / "scripts/check_contract_drift.py")],
            text=True, capture_output=True, check=False,
        )
        sys.stdout.write(drift.stdout)
        if drift.returncode != 0:
            sys.stderr.write(drift.stderr)
            fail("compatibility.json tested_contract has drifted from the sis binary in SIS_BIN")
    else:
        print("contract drift check skipped (set SIS_BIN to a sis binary to run it)")

    print(f"validated {len(EXPECTED)} SIS Agent Skills")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"validation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
