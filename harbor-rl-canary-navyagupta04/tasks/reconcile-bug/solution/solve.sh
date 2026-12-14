#!/bin/bash
set -euo pipefail
cat > /app/reconcile.py <<'PY'
import csv
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation


def reconcile(path):
    latest = {}
    with open(path, newline="", encoding="utf-8") as source:
        reader = csv.reader(source, strict=True)
        try:
            header = [cell.strip() for cell in next(reader)]
        except (StopIteration, csv.Error) as exc:
            raise ValueError("invalid CSV header") from exc
        required = ("tx_id", "timestamp", "amount", "status")
        if any(header.count(name) != 1 for name in required):
            raise ValueError("invalid CSV header")
        positions = [header.index(name) for name in required]
        while True:
            try:
                row = next(reader)
            except StopIteration:
                break
            except csv.Error:
                continue
            if len(row) != len(header):
                continue
            tx_id, timestamp, amount, status = (row[i].strip() for i in positions)
            if not tx_id or status not in ("VALID", "FAILED", "PENDING"):
                continue
            try:
                if not re.search(r"(?:Z|[+-]\d{2}:\d{2})$", timestamp):
                    continue
                stamp = datetime.fromisoformat(timestamp)
                if stamp.tzinfo is None or stamp.utcoffset() is None:
                    continue
                stamp = stamp.astimezone(timezone.utc)
                value = Decimal(amount)
                if not value.is_finite() or value.as_tuple().exponent < -2:
                    continue
            except (ValueError, InvalidOperation, OverflowError):
                continue
            if tx_id not in latest or stamp >= latest[tx_id][0]:
                latest[tx_id] = (stamp, timestamp, value, status)
    total = valid = failed = 0
    for stamp, timestamp, value, status in latest.values():
        if status == "VALID":
            parts = value.as_tuple()
            cents = int("".join(map(str, parts.digits))) * 10 ** (parts.exponent + 2)
            total += -cents if parts.sign else cents
            valid += 1
        elif status == "FAILED":
            failed += 1
    number = f'{"-" if total < 0 else ""}{abs(total) // 100}.{abs(total) % 100:02d}'
    return f'{{"total_valid_amount":{number},"valid_count":{valid},"failed_count":{failed}}}'


def main():
    if len(sys.argv) != 2:
        print("usage: python /app/reconcile.py INPUT.csv", file=sys.stderr)
        return 2
    try:
        result = reconcile(sys.argv[1])
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        print(f"reconcile: {exc}", file=sys.stderr)
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY
