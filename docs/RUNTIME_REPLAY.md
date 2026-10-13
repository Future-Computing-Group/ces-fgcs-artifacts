# Historical runtimes

Updated 2026-10-13. This work is private submission preparation. The supplementary payloads have no download URL or DOI. They supplement candidate 0.1.3; that sealed ZIP and its scientific evidence have not changed.

`runtime-manifest.json` pins the recovered runtime payloads, two input archives, and offline analysis wheels. These provide the original RC25 Docker image, Apptainer image, native classpath, calibrated RQ1 classes, RQ3 scalability JAR, comparison classes/adapters, and Pouta Java/Python environments. Keep these files outside Git. The maintained software build cannot replace these historical identities.

From the artifact repository:

```sh
python3 -B reproduce.py runtime-verify --runtime-dir ../ces-runtime-private
python3 -B reproduce.py runtime-stage \
  --runtime-dir ../ces-runtime-private --work-dir ../ces-runtime-replay
```

Staging verifies every payload first, uses the clean original class archive with no metadata sidecars, creates a fresh directory, checks all 9,120 selected RQ1 configurations, and reconstructs the runtime for all 25 comparison cells. An existing destination is rejected. It never submits jobs or launches measurements. Allow at least 2 GiB for staging, in addition to the recovered payloads. The resulting directory can be copied to a Linux amd64 host with Python 3.12+ and Apptainer. Check its staging receipt after transfer.

## Simulation commands

For native RQ2, use the main README's `replay-rq2` command. For Docker RQ2, first load the private image archive:

```sh
docker load --input ../ces-runtime-private/rc25-linux-amd64.docker.tar.gz
```

Then, from the staged directory, run the original six-case controller using the pinned image ID:

```sh
docker run --rm --platform linux/amd64 --network none --cpus 1 --memory 2g \
  --mount "type=bind,src=$PWD,dst=/replay" --entrypoint python3 \
  sha256:c88c70b9f9922f12ff863dc229d808c32737338b9fbaaa424c10b592117322b9 \
  -B /replay/replay-inputs/rq2/runner.py \
  --control /replay/replay-inputs/rq2/control \
  --output /replay/rq2-docker-results --target docker \
  --java java --classpath '/app/ces.jar:/app/lib/*'
```

For Slurm RQ2, allocate one CPU and 2 GiB, then run:

```sh
apptainer exec --cleanenv --bind "$PWD:/replay" rc25.sif \
  python3 -B /replay/replay-inputs/rq2/runner.py \
  --control /replay/replay-inputs/rq2/control \
  --output /replay/rq2-slurm-results --target slurm \
  --java java --classpath '/app/ces.jar:/app/lib/*'
```

Kubernetes uses the same runner, control, classpath, one CPU and 2 GiB in the pinned amd64 image. It requires a private registry accessible to the cluster and writable result storage. The image mirror digest depends on the registry; verify the loaded image configuration identity before execution. The author validation used a temporary pod without a Service or Route, retained and verified its results, then deleted that pod. Cluster credentials belong outside the artifacts.

For native RQ3, allocate eight CPUs and 32 GiB on Linux amd64. From a fresh staged directory:

```sh
PYTHONPATH="$PWD/replay-inputs/source" python3 -B \
  replay-inputs/source/tools/run_rq3_confirmatory_campaign.py \
  --mode production --output "$PWD/rq3-native-results" \
  --jar "$PWD/rq3-scalability.jar" \
  --jar-sha256 4c08c99287775203d12770cf183c05b2896bbf5b28541e63e5e6ea3730e8afda \
  --sif "$PWD/rc25.sif" \
  --sif-sha256 85249349acacf9c7ba1d2d986d9919521ed5b66cf83f331e79f8ed138fe0918c \
  --source-commit c19de4c4ac27b92ff0ff6bb77781d4c13f9564de
```

For the 75 comparison cases, use the same allocation and unchanged controller. Allow a long allocation for the quadratic baseline topology setup; runtime depends on the host. Keep the original native-library thread controls:

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export RQ3B_REQUIRE_PES_CACHE=true
for cell in "$PWD"/replay-inputs/comparison-inputs/*; do
  PYTHONPATH="$PWD/replay-inputs/source" python3 -B \
    replay-inputs/source/tools/rq3c/run_campaign.py \
    --root "$cell" --sif "$PWD/rc25.sif" --timeout-seconds 28800 || exit 1
done
```

These original RQ3 controllers retain large raw outputs. Check **project quota**, available scratch space, and inode limits before submission; filesystem-wide free space alone is insufficient. The private validation hit the project quota on its first attempt. Its outputs were archived and verified before reclaiming only newly created scratch data. A continuation validated remaining cases using the same scientific controllers, with verified compression between cases. Exact executed drivers and job arguments are retained privately with the validation records. Performance from these validation runs is separate from the original paper measurements.

For all 9,120 selected RQ1 Java configurations, allocate eight CPUs and at least 4 GiB on Linux amd64. From the artifact repository, point to the staged directory:

```sh
python3 -B reproduce.py replay-rq1 --work-dir /absolute/path/ces-runtime-replay
```

This checks the original plan, SIF, original calibrated class snapshot, and every configuration before execution. It runs eight independent Java processes, each with `-Xmx256m -XX:ActiveProcessorCount=1 -XX:+UseSerialGC`, changing only output/model paths. Each task ledger must match its retained SHA-256 exactly. New raw outputs are removed only after that comparison; failing case outputs are retained and pending cases are cancelled. A complete receipt is written only after all cases pass. No empirical tolerance replaces the retained ledger hash.

## Offline analysis installation

The private package contains the eleven locked analysis dependencies as wheels for macOS ARM64/Python 3.14 and Linux amd64/Python 3.12. Both sets installed offline into isolated directories and passed imports and numerical checks; the Linux set also rendered a PNG. This is dependency validation. Full numerical paper reanalysis was previously verified on macOS with the same locked versions.

```sh
python3 -m venv ../ces-analysis-env
../ces-analysis-env/bin/python -m pip install --no-index \
  --find-links ../ces-runtime-private/analysis-wheels-linux-amd64-py312 \
  -r requirements-analysis.txt
```

Use Python 3.12 on Linux for that wheel set; substitute `analysis-wheels-macos-arm64` with Python 3.14 on macOS. A retained pip wheel is available under `bootstrap-wheels` when pip is absent. The recovered Pouta Python is a host runtime, not a ready virtual environment; its separate stdlib/native-library package must be used with the matching loader as recorded in the private execution recipe. Optional manuscript compilation uses a separate captured Tectonic package; the wheel directories do not supply those.

The original Mac Corretto 21.0.4 runtime is also retained. Its 461 files were checked after independent extraction; all six native RQ2 runs then matched 24 scientific CSV hashes using that extracted Java. The original native classpath was reused after complete file verification.

## Offline draft compilation

`tectonic-macos-arm64.tar.gz` contains a relocated copy of the original Tectonic 0.16.9 binary, its transitive Homebrew libraries, and the required TeX cache. The private copies use relative library paths and ad-hoc signatures; original installed binaries were untouched. Independent extraction verified all 845 files and local library links, then compiled the frozen draft with downloads disabled. macOS system frameworks remain required.

After extracting it outside Git, run from the verified candidate's `manuscript` directory:

```sh
TECTONIC_CACHE_DIR=/absolute/path/tectonic-macos-arm64/cache \
  /absolute/path/tectonic-macos-arm64/bin/tectonic \
  --only-cached --untrusted --outdir /absolute/path/fresh-paper-output main.tex
```

Create the output directory first. This is a draft compilation check; pending author corrections and declarations remain. Compiler/library/cache redistribution permissions require review before public deposition.

## Physical environments and limits

The Pouta Java and Python archives preserve the original Ubuntu 24.04 amd64 runtime files and legal notices. Independent extraction verified 179 Java files and 647 Python/native-library files. Both runtimes executed successfully on the original Linux host. macOS x86 emulation was unsuccessful and is not certified. These packages do not recreate the original VM, kernel, CPU scheduling, network, or remote services.

The physical workload and agent source and recorded acquisition arguments remain in the original evidence. This recovery does not rerun physical campaigns or certify identical latency on another machine. RQ1 Java ledger equality, RQ2 scientific CSV equality, RQ3 task terminalization, and host performance are different checks. Report each with its own receipt; do not infer identical timing or memory from deterministic task output.

The RQ1 snapshot contains 156 JVM classes and 156 AppleDouble metadata sidecars. Its original tree identity is preserved privately. A public payload should exclude those sidecars and record the functional class-tree identity separately. The calibrated Java source was recovered against its original manifest; an independent rebuild produced 156 classes and matched every one of the 9,120 selected task ledgers. That full source check is recorded separately from the original-binary replay. A clean archive of the original 156 executable classes was also prepared and verified, excluding only the metadata sidecars.

Before public deposition, assign a version to the combined package, review redistribution permissions and private provenance, deposit immutable payloads and receipts, and add verified download links. No publication or repository visibility change is part of this private workflow.
