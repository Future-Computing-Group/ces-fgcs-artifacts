# CES paper artifacts

This repository reproduces the CES paper prepared for *Future Generation Computer Systems*. The selected package is **0.3.0**. This repository, the software repository and the package remain private.

## Get the package

The verified package is attached to the private [submission-0.3.0 release](https://github.com/Future-Computing-Group/ces-fgcs-artifacts/releases/tag/submission-0.3.0). It is split into five files because the ZIP is 4.6 GB. Repository access and an authenticated GitHub CLI are required. Follow the [download and verification commands](docs/CLEAN_SUBMISSION.md). Package hashes are recorded in [submission-release.json](submission-release.json).

## Reproduce results and figures

Use Python 3.14 on macOS ARM64 or Python 3.12 on Linux amd64. Keep the extracted package, environment and outputs outside this checkout:

```sh
python3 -m venv ../ces-analysis-env
../ces-analysis-env/bin/python -m pip install --require-hashes --only-binary=:all: -r ../ces-fgcs-submission-0.3.0/bundle/requirements-analysis.txt
../ces-analysis-env/bin/python -B reproduce.py all --package-dir ../ces-fgcs-submission-0.3.0 --work-dir ../ces-results
```

This verifies the retained evidence and regenerates eleven numerical analyses and ten scientific PDFs. Allow at least 10 GiB of additional space for extraction and outputs. The [command reference](docs/COMMANDS.md) covers individual analyses, manuscript compilation, simulation replays and source builds. The package README gives the full environment and cluster instructions.

## What has been verified

All 9,120 RQ1 task ledgers matched. RQ2 passed six cases on each of native, Docker, Kubernetes and Slurm, with 96 exact scientific CSV matches. RQ3 passed all 60 native cases and 75 comparison cells; exact ledger checks passed for the native cases and the 25 CES comparison cells. All five historical source components built. Receipts and limits are recorded in [the verification report](validation/minimal-submission-2026-10-14.json).

**Exact RQ3 replay requires Linux amd64 and Temurin 17.0.15+6.** A macOS/Corretto probe matched task counts but differed in ledger bytes. New simulation runs validate scientific outputs; original timing/RSS measurements remain the paper evidence. Physical measurements were reanalysed, not reacquired.

## Contents and licenses

The package contains measurements, accepted raw results, frozen research code, matching source, analysis scripts and figure generators. It downloads five hash-locked Java runtime libraries and eleven Python dependencies; source builds use fourteen Java APIs. Unused native libraries, FFmpeg, MKL, container binaries and offline wheels are excluded. Full historical bundles remain preserved privately.

Research code and tools retain GPL terms and upstream attribution. Author-created measurements and figures use CC BY 4.0. Fonts, manuscript styles and external dependencies retain their own notices; see [NOTICE.md](NOTICE.md).

The maintained software is in [ces-platform](https://github.com/Future-Computing-Group/ces-platform/tree/d88e52023f0fd1af7db80c2e9393774af05f008d). Use the frozen artifact implementations for paper replay. Feature and model development is frozen for submission preparation.

For tooling tests, install `requirements-test.txt` and run `python3 -B -m pytest -q`. Legacy commands without `--package-dir` select the original private 0.1.3 archive. Public access, DOI assignment and submission remain pending.
