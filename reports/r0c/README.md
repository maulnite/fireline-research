# R0-C planning artifacts

Execution update: owner approved controlled execution, but actual staging failed CPU-affinity enforcement. **[Execution report](execution_report.md): BLOCKED_PRETRAINING**, zero fits/trials; no automatic retry. The plan artifacts below retain their original planning status/provenance.

Subsequent diagnostic-only assignment: **[Affinity RCA and new staging attempt](affinity_diagnostics/README.md)** resolved the startup blocker and exhaustively verified staging under unchanged limits. Attempt01 remains unchanged; attempt02 is STAGING_VERIFIED_NO_TRAINING and stops for technical review.

**Plan only; no training/HPO authorization.**

- [Execution plan](execution_plan.md): original behavior, future commands, dependencies, artifact contract, proposed compute/tolerances, methodological limitations and blockers.
- [Machine-readable plan](../../configs/r0c/plan.json): source checksums, path mapping, splits, seeds and complete fit scope.
- [Input preflight](preflight.json): read-only verification of 39 files, 81 features, keys/masks/labels and released baseline probabilities. Staging/training were not executed.
- [Planning validation](planning_validation.json): checks run, dependency-resolution status, source hashes and checks still deferred.
- [Dependency pins](../../configs/r0c/requirements.in) and [proposed resolved hash lock](../../configs/r0c/requirements.proposed.lock): not installed or certified as the original producer runtime.
- [Preparation script](../../scripts/r0c_prepare_inputs.py): default preflight only; `--stage` reserved for approved execution into a fresh workspace.
- [Sequential merge preparation](../review/sequential_merge.md): PR #1 before #2; R0-C remains separate.
