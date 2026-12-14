# Evidence status

`local_checks.json` contains real local Python executions of explicitly authored
mutants. It is not a Harbor result and contains no model trajectories.

The baseline and ablation result/trajectory files are pending because Docker and
an LLM provider key were unavailable. `manage.py` stages immutable task copies,
exports actual Harbor evidence, and calculates advantages after isolated regrading.
See the main README for commands and the video runbook for the live canaries.

Do not rename local evidence to `result.json` or `trajectory.json`; those names
are reserved here for actual Harbor outputs.
