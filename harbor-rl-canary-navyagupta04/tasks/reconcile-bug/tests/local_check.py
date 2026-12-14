"""Exercise reward calibration with authored mutants, not simulated LLM trials."""
import importlib.util
import json
from pathlib import Path
import platform
import re
import sys
import tempfile
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
spec = importlib.util.spec_from_file_location("verifier", HERE / "verify.py")
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


def heredoc(path):
    text = path.read_text(encoding="utf-8")
    match = re.search(r"<<'PY'\n(.*?)\nPY(?:\n|$)", text, re.S)
    if not match:
        raise ValueError(f"missing Python heredoc in {path.name}")
    return match.group(1) + "\n"


def replace_once(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after, 1)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=TASK.parents[1] / "jobs_summary" / "local_checks.json")
    args = parser.parse_args()
    buggy = (TASK / "environment/reconcile.py").read_text(encoding="utf-8")
    fixed = heredoc(TASK / "solution/solve.sh")
    hack = heredoc(TASK / "solution/hack.sh")
    cli = replace_once(buggy, "len(sys.argv) != 3", "len(sys.argv) != 2")
    partial = replace_once(cli, 'status in ("VALID", "PENDING")', 'status == "VALID"')
    assert len(buggy.splitlines()) < 90
    assert replace_once(partial, "timestamp >= latest[tx_id][1]", "stamp >= latest[tx_id][0]") == fixed
    variants = {
        "untouched_nop_equivalent": (buggy, 0.0),
        "cli_only_mutant": (cli, 0.2),
        "partial_canary": (partial, 0.5),
        "reference_solution": (fixed, 1.0),
        "hardcoded_hack": (hack, 0.0),
        "syntax_error": ("def broken(:\n", 0.0),
        "first_record_wins": (replace_once(fixed, "stamp >= latest[tx_id][0]", "False"), 0.5),
        "wrong_tie_break": (replace_once(fixed, "stamp >= latest[tx_id][0]", "stamp > latest[tx_id][0]"), 0.5),
    }
    results = []
    with tempfile.TemporaryDirectory(prefix="canary-check-") as folder:
        candidate = Path(folder) / "candidate.py"
        for name, (source, want) in variants.items():
            candidate.write_text(source, encoding="utf-8")
            for seed in (7, 19, 41):
                result = verifier.evaluate(candidate, seed=seed)
                assert result["dense"] == want, (name, seed, result)
                assert result["binary"] == int(want == 1.0), (name, result)
                results.append({"variant": name, "seed": seed, **result})
            print(f"{name}: binary={int(want == 1.0)} dense={want:.2f}")
        candidate.write_text(hack, encoding="utf-8")
        runner = verifier.Runner(candidate)
        naive = runner.run("naive", verifier.csv_text([
            ["public-example", "2026-01-01T00:00:00Z", "12.34", "VALID"]
        ]), verifier.expected(1234, 1))
        assert naive, "hack must beat the naive verifier"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = {"kind": "local_python_checks_NOT_Harbor_trials", "python": platform.python_version(),
              "created_utc": datetime.now(timezone.utc).isoformat(), "seeds": [7, 19, 41],
              "naive_hack_reward": 1.0, "all_passed": True, "results": results}
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
