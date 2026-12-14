#!/bin/bash
set -euo pipefail
mkdir -p /logs/verifier
# Fail closed even if the verifier itself encounters an infrastructure error.
printf '0.00\n' > /logs/verifier/reward.txt
/usr/local/bin/python -I /tests/verify.py --candidate /app/reconcile.py --mode dense --out /logs/verifier
