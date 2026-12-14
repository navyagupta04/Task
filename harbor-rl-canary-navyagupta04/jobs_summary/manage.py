"""Freeze experiments, export real Harbor evidence, and regrade saved candidates.

Run from the submission directory. No fabricated trials or trajectories.
"""
import argparse
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
TASK = ROOT / "tasks/reconcile-bug"


def digest_tree(path):
    return {str(p.relative_to(path)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(path.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def prepare(args):
    destination = ROOT / "experiments" / args.run / "reconcile-bug"
    if destination.exists():
        raise SystemExit("Snapshot already exists; use a new run name instead of overwriting evidence.")
    if args.run == "ablation":
        baseline = ROOT / "experiments/baseline/reconcile-bug"
        if not baseline.exists() or not args.clarification:
            raise SystemExit("Prepare baseline first, then pass --clarification FILE based on an observed failure.")
        clarification = args.clarification.read_text(encoding="utf-8").strip()
        if not clarification:
            raise SystemExit("Clarification must be nonempty.")
        shutil.copytree(baseline, destination, ignore=shutil.ignore_patterns("__pycache__"))
        instruction = destination / "instruction.md"
        instruction.write_text(instruction.read_text(encoding="utf-8") + "\n" + clarification + "\n", encoding="utf-8")
        before, after = digest_tree(baseline), digest_tree(destination)
        assert [k for k in before if before[k] != after[k]] == ["instruction.md"]
    else:
        shutil.copytree(TASK, destination, ignore=shutil.ignore_patterns("__pycache__"))
        test = destination / "tests/test.sh"
        test.write_text(test.read_text(encoding="utf-8").replace("--mode dense", "--mode binary"), encoding="utf-8", newline="\n")
    manifest = {"run": args.run, "mode": "binary", "hashes": digest_tree(destination)}
    manifest_path = ROOT / "jobs_summary" / f"{args.run}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Frozen {args.run}: {destination}")


def scrub(value):
    # Exact environment-secret replacement; don't export any agent env/config files.
    secrets = [v for k, v in os.environ.items()
               if any(word in k.upper() for word in ("API_KEY", "TOKEN", "SECRET", "PASSWORD")) and len(v) >= 8]
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, "[REDACTED]")
        return value
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if any(s in k.lower() for s in ("api_key", "access_token", "password"))
                    else scrub(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def export(args):
    source = args.job.resolve()
    target = ROOT / "jobs_summary" / args.run
    if target.exists():
        raise SystemExit("Export already exists; do not mix or overwrite runs.")
    trajectories = list(source.rglob("trajectory.json"))
    if len(trajectories) != 3:
        raise SystemExit(f"Expected exactly 3 trajectories, found {len(trajectories)}.")
    manifest = ROOT / "jobs_summary" / f"{args.run}_manifest.json"
    frozen = ROOT / "experiments" / args.run / "reconcile-bug"
    if not manifest.exists() or json.loads(manifest.read_text())["hashes"] != digest_tree(frozen):
        raise SystemExit("Frozen task changed or manifest missing.")
    for p in sorted(source.rglob("*")):
        if not p.is_file():
            continue
        if p.name not in {"result.json", "trajectory.json", "reconcile.py", "checks.json", "reward.txt"}:
            continue
        out = target / p.relative_to(source)
        out.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix == ".json":
            out.write_text(json.dumps(scrub(json.loads(p.read_text(encoding="utf-8"))), indent=2) + "\n", encoding="utf-8")
        else:
            out.write_text(scrub(p.read_text(encoding="utf-8")), encoding="utf-8")
    for trajectory in target.rglob("trajectory.json"):
        trial = trajectory.parent.parent
        if not (trial / "result.json").exists() or not list((trial / "artifacts").rglob("reconcile.py")):
            raise SystemExit(f"Trial missing result or candidate artifact: {trial}. Preserve the job and inspect it.")
    shutil.copytree(frozen, target / "task_snapshot", ignore=shutil.ignore_patterns("__pycache__"))
    print(f"Exported {target}; inspect for secrets before committing.")


def rescore(args):
    directory = ROOT / "jobs_summary" / args.run
    trajectories = sorted(directory.rglob("trajectory.json"))
    if len(trajectories) != 3:
        raise SystemExit("Export three genuine trials first.")
    trials = []
    for trajectory in trajectories:
        trial = trajectory.parent.parent
        result = json.loads((trial / "result.json").read_text(encoding="utf-8"))
        if result.get("exception_info"):
            raise SystemExit(f"Infrastructure/agent error in {trial.name}; inspect rather than treating it as a task failure.")
        candidates = list((trial / "artifacts").rglob("reconcile.py"))
        if len(candidates) != 1:
            raise SystemExit(f"Expected one captured candidate for {trial.name}")
        with tempfile.TemporaryDirectory(prefix="regrade-") as folder:
            command = ["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL",
                       "--security-opt", "no-new-privileges", "--pids-limit", "64", "--memory", "256m", "--cpus", "1",
                       "-v", f"{candidates[0].resolve()}:/candidate.py:ro",
                       "-v", f"{TASK / 'tests'}:/tests:ro", "-v", f"{folder}:/grade",
                       "python:3.12-slim", "python", "-I", "/tests/verify.py", "--candidate", "/candidate.py",
                       "--mode", "dense", "--out", "/grade"]
            subprocess.run(command, check=True)
            checks = json.loads((Path(folder) / "checks.json").read_text())
        rewards = (result.get("verifier_result") or {}).get("rewards") or {}
        original_binary = rewards.get("reward")
        if original_binary not in (0, 1):
            raise SystemExit(f"Missing binary Harbor reward for {trial.name}")
        if original_binary != checks["binary"]:
            raise SystemExit(f"Randomized replay disagrees with original binary reward for {trial.name}; investigate flakiness.")
        (trial / "dense_regrade.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
        trials.append({"trial": trial.name, "binary": original_binary, "dense": checks["dense"],
                       "candidate_sha256": checks["candidate_sha256"]})
    for kind in ("binary", "dense"):
        mean = sum(Decimal(str(t[kind])) for t in trials) / 3
        for t in trials:
            t[kind + "_advantage"] = str(Decimal(str(t[kind])) - mean)
    report = {"run": args.run, "trials": trials,
              "mean_binary": str(sum(Decimal(str(t["binary"])) for t in trials) / 3),
              "mean_dense": str(sum(Decimal(str(t["dense"])) for t in trials) / 3)}
    (directory / "advantage.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("run", choices=["baseline", "ablation"])
    p.add_argument("--clarification", type=Path)
    p.set_defaults(func=prepare)
    p = sub.add_parser("export")
    p.add_argument("run", choices=["baseline", "ablation"])
    p.add_argument("job", type=Path)
    p.set_defaults(func=export)
    p = sub.add_parser("rescore")
    p.add_argument("run", choices=["baseline", "ablation"])
    p.set_defaults(func=rescore)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
