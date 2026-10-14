# Commands

Use `reproduce.py COMMAND --package-dir /path/to/package` for the selected clean submission. This first checks the selected launcher/manifest, then delegates to the package's verified entry point.

| Command | Result |
|---|---|
| `submission-verify` | Verify every package file. |
| `all --work-dir DIR` | Regenerate numerical results and figures. Optional `--replay-rq2` and `--paper`. |
| `results --work-dir DIR` | Run all eleven numerical analyses against retained evidence. |
| `figures --work-dir DIR` | Render figures after successful matching analyses. |
| `paper --work-dir DIR` | Compile the frozen manuscript with installed Tectonic. |
| `runtime-stage --work-dir DIR` | Atomically stage frozen inputs and five verified Java libraries. |
| `replay-rq1 --work-dir STAGE --java JAVA` | Check all 9,120 exact task ledgers. |
| `replay-rq2 --work-dir DIR --java JAVA --target TARGET` | Six cases and 24 exact CSV comparisons; native/Docker/Kubernetes/Slurm. |
| `replay-rq3-native --work-dir STAGE --java JAVA` | Check all 60 native cases, exact ledgers and scientific counters. |
| `replay-rq3-comparison --work-dir STAGE --java JAVA` | Check all 75 comparison cases; optional `--cell` for one frozen seed block. |
| `build-source --component NAME --work-dir DIR --javac JAVAC` | Build `rq1`, `rc25`, `rq3`, `eisim` or `pureedgesim` with fourteen verified APIs. |

The package README gives host requirements and Docker/Kubernetes adapter settings. Work directories must be outside the package and repository. Optional `--evidence-dir DIR` reuses evidence after full verification. Failure produces no complete receipt; preserve diagnostics and choose a fresh run directory.

Legacy commands without `--package-dir` retain the original archive selected by `artifact-release.json`. The historical runtime instructions and earlier receipts remain available for the privately preserved full bundle. `submission-release.json` identifies the clean submission selection; no public DOI/download is assigned yet.
