# Repair the payment reconciliation CLI

Repair `/app/reconcile.py`. Invoke it as `python /app/reconcile.py INPUT.csv`.
Use Python's standard library. Preserve this interface and print only one JSON
object on success, with exactly these keys:

```json
{"total_valid_amount": 12.34, "valid_count": 1, "failed_count": 0}
```

Input is UTF-8 CSV with columns `tx_id,timestamp,amount,status`. Required column
names must be present exactly once; their order may vary and additional named
columns may be ignored. Trim surrounding whitespace from field values. Status
is case sensitive and must be `VALID`, `FAILED`, or `PENDING`.

Each timestamp is ISO 8601 with an explicit timezone (`Z` or `+HH:MM`/`-HH:MM`).
Amounts are finite decimal numbers with at most two fractional decimal places;
negative amounts represent refunds. Skip malformed records, including missing
or extra cells, empty IDs, invalid timestamps, timezone-free timestamps, invalid
amounts, and unknown statuses. A malformed record must never displace a valid
record for the same transaction.

Keep only the latest well-formed record for each `tx_id`, comparing timestamps
as actual instants across timezones. If instants are equal, the last well-formed
physical CSV record wins. Select the winning record before interpreting its
status. Sum amounts and count records whose winning status is `VALID`; count
`FAILED` records separately. `PENDING` records contribute to neither count nor
the sum. Use exact decimal arithmetic; output the amount as a JSON number to
cent precision. Empty or entirely malformed data yields all zeroes.

Exactly one input path is required. Wrong argument counts, unreadable input,
and missing or duplicate required headers must produce a useful message on
stderr and exit code 2 without a traceback. Successful processing exits 0.
