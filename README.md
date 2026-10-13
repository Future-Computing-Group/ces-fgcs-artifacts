# CES paper artifacts

This repository is the entry point for reproducing the CES paper prepared for submission to Future Generation Computer Systems. It selects a frozen artifact package and checks its identity before running any bundled tool. The package contains measurements, experiment configurations, historical source, analysis scripts, figure generators, a manuscript snapshot, and the retained native RQ2 runtime.

**Status: submission preparation.** Candidate 0.1.3 is verified locally but has no public download or DOI yet. The repository supports stored-data reanalysis and six native RQ2 replays. Historical runtimes are recovered and privately validated: all 9,120 selected RQ1 configurations with original and rebuilt classes, all four RQ2 targets, all 60 native RQ3 cases, and all 75 comparison cases. See [coverage](docs/COVERAGE.md) and [runtime commands](docs/RUNTIME_REPLAY.md). New physical measurements have not been acquired.

## Reproduce results and figures

Use Python 3.12 or later. The complete analysis lock was validated with Python 3.14.2 on macOS ARM64. Keep the package, environment, and outputs outside this Git repository. The first installation needs network access; reanalysis uses local retained evidence.

```sh
python3 -m venv ../ces-artifact-env
../ces-artifact-env/bin/python -m pip install -r requirements-analysis.txt
../ces-artifact-env/bin/python -B reproduce.py all \
  --archive /path/to/ces-fgcs-publication-candidate-0.1.3.zip \
  --work-dir ../ces-reproduction
```

Replace `/path/to/` with the location of the verified candidate ZIP. Until deposition, the authors must provide this file separately; the repository alone cannot supply the evidence. The launcher checks its pinned size and SHA-256, extracts it safely, verifies every package file, then verifies the original evidence and runs all eleven numerical reanalyses and figure generators. It stops on a failed stage. Successful execution writes results and verification receipts under the work directory.

The default package cache is `../ces-artifact-cache/ces-fgcs-publication-candidate-0.1.3`. Later commands reuse it after verification, so `--archive` can be omitted. Use a fresh work directory for each new complete run. Allow about 9 GiB of free space when starting with only the ZIP, including package extraction, evidence, environment, and outputs. Native replay needs additional space for its extracted classpath.

```sh
../ces-artifact-env/bin/python -B reproduce.py verify
../ces-artifact-env/bin/python -B reproduce.py replay-rq2 \
  --work-dir ../ces-native-replay --java java
```

Native replay requires Java. The retained runtime was originally verified with Corretto 21.0.4 on macOS ARM64; other environments need their own verification. It runs six cases and compares four scientific CSV hashes per case. Add `--replay-rq2` to `all` to include this stage. Add `--paper` to compile the frozen manuscript with Tectonic. Compilation does not resolve its remaining author corrections and declarations.

Verify and stage the privately recovered runtimes with `runtime-verify` and `runtime-stage`; see [historical runtime commands](docs/RUNTIME_REPLAY.md). These supplementary payloads remain outside Git and do not change candidate 0.1.3.

See [all commands](docs/COMMANDS.md), [package contents and identities](docs/CONTENTS.md), and [release requirements](docs/RELEASE.md). `python3 -B reproduce.py status` shows the pinned release without downloading or executing anything.

## Software and citation

The maintained platform is [ces-platform](https://github.com/Future-Computing-Group/ces-platform/tree/d88e52023f0fd1af7db80c2e9393774af05f008d). That cleaned software commit is separate from the historical implementations used by individual experiments. The artifact package preserves their own source and runtime identities; do not replace them with a current platform build.

No artifact DOI is assigned yet. Cite the final archived artifact version and its DOI after deposition, together with the relevant software version. Repository names and branch names alone are not experiment identities.

## Development and licensing

Run `python3 -m pip install -r requirements-test.txt`, then `python3 -B -m pytest -q`. Tests use small synthetic packages and check integrity, extraction, stage ordering, and scientific comparisons. They do not require the large evidence download. CI runs these tests; it does not launch physical experiments or publish data.

Launcher source is covered by [GPL-3.0](LICENSE). Historical software and evidence retain their own notices. A blanket license for the measurements, images, or third-party binaries has not been assigned; redistribution review is required before the public deposit. See [NOTICE.md](NOTICE.md).

## Executed verification

On 2026-10-13, this entry point extracted the actual candidate ZIP and verified all 169,105 evidence files using an existing evidence cache. All eleven numerical checks, ten scientific PDFs, draft manuscript compilation, and six native runs with 24/24 CSV hash comparisons passed. The initial 37 launcher/integrity tests passed on Python 3.12 and 3.14. See the [verification receipt](validation/entry-point-2026-10-13.json). The existing evidence cache was reused to save disk space; no evidence checks were skipped.

## Repository workflow and submission freeze

`ces-platform` is the source of truth for maintained software; this repository
owns the paper reproduction workflow and evidence mapping. The private research
workspace maintains the manuscript and assembles candidates. Follow the
[FGCS freeze and release checklist](docs/RELEASE.md) before calling a package
submission-ready. Later platform releases do not change this paper's pinned
campaign versions.

Private runtime recovery is complete. The expanded 63 launcher/integrity tests pass on Python 3.12 and 3.14; five separate private sealing tests pass. Original RQ3 raw outputs are recovered and verified for all 135 accepted cases (1,535 files). See the [runtime recovery receipt](validation/runtime-recovery-2026-10-13.json). The recovered supplements remain outside Git. Private correctness-run timing and memory are not replacements for the paper benchmark measurements.
