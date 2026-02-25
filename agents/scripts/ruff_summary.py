#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any


def resolve_ruff_binary(project_root: Path, explicit_binary: str | None) -> str:
    if explicit_binary:
        return explicit_binary

    local_binary = project_root / ".venv" / "bin" / "ruff"
    if local_binary.exists():
        return str(local_binary)

    system_binary = shutil.which("ruff")
    if system_binary:
        return system_binary

    raise SystemExit("Could not find `ruff`. Install it or activate a virtual environment.")


def run_ruff(ruff_binary: str, target: Path, config: Path) -> list[dict[str, Any]]:
    command = [
        ruff_binary,
        "check",
        str(target),
        "--config",
        str(config),
        "--output-format",
        "json",
    ]
    result = subprocess.run(command, capture_output=True, text=True)

    if result.returncode not in (0, 1):
        if result.stderr:
            sys.stderr.write(result.stderr)
        elif result.stdout:
            sys.stderr.write(result.stdout)
        raise SystemExit(result.returncode)

    try:
        return json.loads(result.stdout or "[]")
    except json.JSONDecodeError as exc:
        if result.stderr:
            sys.stderr.write(result.stderr)
        raise SystemExit(f"Failed to parse Ruff JSON output: {exc}") from exc


def print_summary(findings: list[dict[str, Any]], top: int) -> None:
    total = len(findings)
    by_family: Counter[str] = Counter()
    by_rule: Counter[str] = Counter()

    for finding in findings:
        code = finding.get("code", "UNKNOWN")
        by_rule[code] += 1
        family = code[0] if code and code[0].isalpha() else "other"
        by_family[family] += 1

    print(f"Total findings: {total}")
    print("By family:")
    for family, count in sorted(by_family.items(), key=lambda item: (-item[1], item[0])):
        print(f"  {family}: {count}")

    print(f"By rule (top {top}):")
    for rule, count in by_rule.most_common(top):
        print(f"  {rule}: {count}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Ruff and print a summary of issue types.",
    )
    parser.add_argument(
        "--target",
        default=".",
        help="Path to lint (relative to agents/ if not absolute). Default: .",
    )
    parser.add_argument(
        "--config",
        default="ruff.toml",
        help="Ruff config path (relative to agents/ if not absolute). Default: ruff.toml",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="Number of top rule codes to print. Default: 20",
    )
    parser.add_argument(
        "--json-out",
        help="Optional path to save raw Ruff JSON output.",
    )
    parser.add_argument(
        "--ruff-binary",
        help="Optional Ruff binary path. Defaults to agents/.venv/bin/ruff, then PATH.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    project_root = Path(__file__).resolve().parents[1]

    target = Path(args.target)
    if not target.is_absolute():
        target = project_root / target
    target = target.resolve()

    config = Path(args.config)
    if not config.is_absolute():
        config = project_root / config
    config = config.resolve()

    ruff_binary = resolve_ruff_binary(project_root, args.ruff_binary)
    findings = run_ruff(ruff_binary, target, config)

    if args.json_out:
        output_path = Path(args.json_out)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(findings, indent=2))

    print_summary(findings, args.top)


if __name__ == "__main__":
    main()
