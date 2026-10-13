# Commands

Run commands from the repository root with the analysis environment's Python. `reproduce.py` is the entry point; underlying frozen scientific scripts stay inside the package.

| Command | What it does |
|---|---|
| `status` | Shows release identity and availability; no evidence is needed. |
| `commands` | Displays this command guide. |
| `runtime-verify --runtime-dir DIR` | Verifies the privately recovered runtime and input archives. |
| `runtime-stage --runtime-dir DIR --work-dir DIR` | Reconstructs all historical replay inputs in a fresh external directory; submits no jobs. |
| `replay-rq1 --work-dir DIR` | On Linux/Apptainer, verifies staged identities and checks all 9,120 original task-ledger hashes. |
| `private-package-verify --package-dir DIR` | Checks the complete privately assembled package against its separate pinned inventory. File identity and scientific replay receipts remain separate checks. |
| `prepare --archive ZIP` | Checks and safely extracts the pinned ZIP into the external cache. |
| `verify` | Verifies the complete publication package. |
| `verify --work-dir DIR` | Also extracts and verifies the original evidence. |
| `results --work-dir DIR` | Verifies inputs, runs eight evidence tests and eleven analyses, then compares regenerated numerical claims. |
| `figures --work-dir DIR` | Uses matching successful analysis receipts to regenerate ten scientific PDFs and accompanying files. |
| `paper --work-dir DIR` | Compiles the frozen manuscript with Tectonic. |
| `replay-rq2 --work-dir DIR --java JAVA` | Runs six retained native RQ2 cases and checks 24 scientific CSV hashes. |
| `all --work-dir DIR` | Runs results and figures in order. Add `--paper` or `--replay-rq2` for those stages. |

Supply `--archive /path/candidate.zip` on the first command that needs a package. The pinned identity is in `artifact-release.json`. Use `--bundle-dir /path/extracted-candidate` for an existing package; it receives the same release and inventory checks. Bundles and output directories must be outside this repository.

To reuse already extracted evidence, add `--evidence-dir /path/ces-fgcs-evidence-1.2.0`. Its manifest and verifier are bound to the selected release before execution, and every evidence file is checked. This saves disk space without skipping evidence verification.

Successful result regeneration creates `analysis/verification.json`, `tables/claims.json`, and `results-verification.json`. Figure generation creates `figures/` and `figures-verification.json`. Native replay writes its own receipt. A partial output directory is not a successful run; retain diagnostics and choose a new directory before retrying.

For acquisition scripts and their original arguments, inspect `COMMANDS.md`, `CLI_REFERENCE.md`, and the evidence's `EXECUTION_RECORDS.md` inside the verified package. Those launchers retain original site and allocation context. They are not a portable one-command replication workflow, and the repository launcher does not submit jobs, change physical protocols, or contact measurement hosts.

Additional simulation commands and runtime requirements are in [RUNTIME_REPLAY.md](RUNTIME_REPLAY.md).
