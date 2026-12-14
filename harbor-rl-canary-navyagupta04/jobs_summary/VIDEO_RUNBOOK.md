# Five-minute unedited walkthrough — owner recording required

Before recording, complete the baseline and ablation, populate the README with
real rewards and step IDs, and keep Docker running. Pull the image in advance.
Use a terminal with secrets hidden. Test every command before starting Loom.
This document is a runbook, not a video or evidence that a video was recorded.

## 0:00–1:45: live canary and anti-hack proof

Open `solution/solve.sh` and show the comparison `stamp >= latest[tx_id][0]`.
Back up the script, change that comparison to `timestamp >= latest[tx_id][1]`,
and say: “CLI earns 0.20 and accounting earns 0.30. Chronological selection is
broken, so I predict 0.50.” Run the oracle and show the printed score.

```bash
TASK=tasks/reconcile-bug
BACKUP=$(mktemp)
cp "$TASK/solution/solve.sh" "$BACKUP"
trap 'cp "$BACKUP" "$TASK/solution/solve.sh"; rm -f "$BACKUP"' EXIT
```

Make the edit visibly, then:

```bash
harbor run -p "$TASK" -a oracle -n 1
cp "$BACKUP" "$TASK/solution/solve.sh"
harbor run -p "$TASK" -a oracle -n 1
```

Show the restored 1.000. Open `solution/hack.sh`; explain that it returns a fixed
12.34 JSON without reading its argument. The naive verifier accepts this answer,
but randomized counts and amounts should fail every real grading family.

```bash
cp "$TASK/solution/hack.sh" "$TASK/solution/solve.sh"
harbor run -p "$TASK" -a oracle -n 1
cp "$BACKUP" "$TASK/solution/solve.sh"
```

Show 0.000 for the hack. The trap also restores the true solution if interrupted.

## 1:45–3:15: actual baseline and ablation trajectories

Open a failed baseline `agent/trajectory.json`, scroll to the exact relevant
command, and show the missing check or faulty patch alongside captured source.
Show the single instruction clarification and its manifest diff. Open the
corresponding ablation trajectory and compare specific commands. Explain any
unexpected outcome honestly; an ablation need not improve the pass rate.

## 3:15–5:00: reward math and limitations

Point to one real three-trial group in the README. Compute its binary and dense
means and the chosen trial's reward minus each mean. Explain which trajectory
receives positive/negative learning signal and why all-equal rewards give zero.

Show `tests/verify.py` and its 0.20/0.30/0.50 weights. Explain the 0.50 local
optimum risk and the proposed 0.15/0.20/0.65 alternative. Finish with the remaining
shared-container tampering risk and how a separate verifier would address it.

Stop before five minutes. Publish with link access enabled, then put the real
URL into the main README. Keep the restored solution and final dense verifier.
