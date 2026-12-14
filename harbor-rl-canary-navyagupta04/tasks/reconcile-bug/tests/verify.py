"""Black-box grading. Never import candidate code into the verifier process."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from decimal import Decimal

WEIGHTS = {"cli": Decimal("0.20"), "accounting": Decimal("0.30"), "edge": Decimal("0.50")}
HEADER = ["tx_id", "timestamp", "amount", "status"]


def csv_text(rows, header=HEADER):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue()


def expected(cents=0, valid=0, failed=0):
    return {"total_valid_amount": Decimal(cents) / 100, "valid_count": valid, "failed_count": failed}


def parse_output(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    obj = json.loads(raw, parse_float=Decimal, object_pairs_hook=unique)
    if not isinstance(obj, dict) or set(obj) != set(expected()):
        raise ValueError("wrong output schema")
    for key in ("valid_count", "failed_count"):
        if type(obj[key]) is not int or obj[key] < 0:
            raise ValueError("counts must be nonnegative integers")
    amount = obj["total_valid_amount"]
    if type(amount) not in (int, Decimal) or not Decimal(amount).is_finite():
        raise ValueError("amount must be a finite JSON number")
    return obj


class Runner:
    def __init__(self, candidate):
        self.candidate = str(candidate.resolve())
        self.records = []

    def run(self, name, text, want=None, arguments=None, code=0):
        with tempfile.TemporaryDirectory(prefix="reconcile-") as folder:
            path = Path(folder) / (os.urandom(8).hex() + ".csv")
            path.write_text(text, encoding="utf-8")
            args = [str(path)] if arguments is None else arguments
            try:
                result = subprocess.run(
                    [sys.executable, "-I", self.candidate, *args],
                    cwd=folder, capture_output=True, text=True, timeout=3,
                    env={k: v for k, v in os.environ.items()
                         if k in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}},
                )
                ok = result.returncode == code
                if code == 0:
                    ok = ok and parse_output(result.stdout) == want
                else:
                    ok = ok and bool(result.stderr.strip()) and "Traceback" not in result.stderr
                detail = "pass" if ok else "wrong output or exit status"
            except (OSError, ValueError, subprocess.TimeoutExpired, TypeError) as exc:
                ok, detail = False, type(exc).__name__
        self.records.append({"name": name, "passed": ok, "detail": detail})
        return ok


def evaluate(candidate, seed=None):
    rng = random.Random(seed if seed is not None else int.from_bytes(os.urandom(16), "big"))
    runner = Runner(candidate)
    groups = {}
    checks = []
    # Easy check deliberately avoids statuses and duplicate IDs used elsewhere.
    for i in range(3):
        n = rng.randint(2, 8)
        rows = [[os.urandom(8).hex(), "2026-01-01T00:00:00Z", "0.00", "VALID"] for _ in range(n)]
        checks.append(runner.run(f"cli-valid-{i}", csv_text(rows), expected(valid=n)))
    checks.append(runner.run("cli-empty", csv_text([]), expected()))
    for name, args in [("cli-no-args", []), ("cli-extra-args", ["a", "b"]),
                       ("cli-missing-file", ["missing-" + os.urandom(8).hex()])]:
        checks.append(runner.run(name, "", arguments=args, code=2))
    checks.append(runner.run("cli-invalid-header", "tx_id,amount\nx,1.00\n", code=2))
    checks.append(runner.run("cli-duplicate-header", "tx_id,timestamp,amount,status,tx_id\n", code=2))
    groups["cli"] = all(checks)

    checks = []
    for i in range(5):
        rows, cents, valid, failed = [], 0, 0, 0
        for j in range(16):
            amount = rng.randint(-20000, 50000)
            status = ["VALID", "FAILED", "PENDING"][j % 3]
            rows.append([f" {os.urandom(7).hex()} ", " 2026-01-01T00:00:00Z ",
                         f" {Decimal(amount) / 100:.2f} ", f" {status} "])
            if status == "VALID":
                cents, valid = cents + amount, valid + 1
            failed += status == "FAILED"
        rng.shuffle(rows)
        checks.append(runner.run(f"accounting-{i}", csv_text(rows), expected(cents, valid, failed)))
    checks.append(runner.run("decimal-cents", csv_text([
        [str(i), "2026-01-01T00:00:00Z", "0.01", "VALID"] for i in range(101)
    ]), expected(101, 101)))
    groups["accounting"] = all(checks)

    checks = []
    for i in range(5):
        a, b, c, d, e = [os.urandom(8).hex() for _ in range(5)]
        amount = rng.randint(100, 99999)
        money = f"{Decimal(amount) / 100:.2f}"
        rows = [
            # Lexical order disagrees with chronological order in both directions.
            [a, "2026-01-02T00:15:00+14:00", "900.00", "VALID"],
            [a, "2026-01-01T23:00:00-05:00", money, "VALID"],
            [b, "2026-01-01T23:00:00-05:00", "800.00", "FAILED"],
            [b, "2026-01-02T00:15:00+14:00", "700.00", "VALID"],
            [c, "2026-01-03T10:00:00+02:00", "600.00", "VALID"],
            [c, "2026-01-03T08:00:00Z", "500.00", "PENDING"],
            [d, "2026-01-03T00:00:00Z", "400.00", "VALID"],
            [d, "2026-01-04T00:00:00Z", "300.00", "PENDING"],
            [e, "2026-01-03T00:00:00Z", "-0.03", "VALID"],
            [a, "2027-01-01T00:00:00Z", "NaN", "VALID"],
            [a, "2027-01-01T00:00:00Z", "100.001", "VALID"],
            [a, "2027-01-01T00:00:00", "200.00", "VALID"],
            [a, "not-a-time", "200.00", "VALID"],
            [a, "2027-01-01T00:00:00Z", "200.00", "UNKNOWN"],
            [a, "2027-01-01T00:00:00Z", "Infinity", "VALID"],
            ["", "2027-01-01T00:00:00Z", "200.00", "VALID"],
            [a, "2027-01-01T00:00:00Z", "200.00"],
            [a, "2027-01-01T00:00:00Z", "200.00", "VALID", "extra"],
        ]
        checks.append(runner.run(f"edge-{i}", csv_text(rows), expected(amount - 3, 2, 1)))
    # A tie must follow physical order in both directions.
    for statuses, want in [(["VALID", "FAILED"], expected(failed=1)),
                           (["FAILED", "VALID"], expected(321, 1))]:
        rows = [["same", stamp, "3.21", status] for stamp, status in zip(
            ["2026-01-03T08:00:00Z", "2026-01-03T10:00:00+02:00"], statuses)]
        checks.append(runner.run("equal-instants-" + statuses[-1], csv_text(rows), want))
    checks.append(runner.run("columns", csv_text([
        ["VALID", "1.25", "2026-01-01T00:00:00Z", "quoted,id", "ignored"]
    ], ["status", "amount", "timestamp", "tx_id", "note"]), expected(125, 1)))
    checks.append(runner.run("all-malformed", csv_text([
        ["x", "bad", "1", "VALID"], ["y", "2026-01-01T00:00:00Z", "NaN", "VALID"]
    ]), expected()))
    groups["edge"] = all(checks)
    dense = sum((WEIGHTS[key] for key, passed in groups.items() if passed), Decimal(0))
    return {"groups": groups, "binary": int(all(groups.values())), "dense": float(dense),
            "weights": {k: float(v) for k, v in WEIGHTS.items()}, "checks": runner.records,
            "candidate_sha256": hashlib.sha256(candidate.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--mode", choices=["binary", "dense"], default="dense")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, help="local reproducibility only; Harbor uses fresh entropy")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "reward.txt").write_text("0.00\n", encoding="utf-8")
    result = evaluate(args.candidate, args.seed)
    result["mode"] = args.mode
    (args.out / "checks.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (args.out / "reward.txt").write_text(f"{result[args.mode]:.2f}\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("groups", "binary", "dense")}))


if __name__ == "__main__":
    main()
