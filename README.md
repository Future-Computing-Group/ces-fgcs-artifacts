# CES manuscript artifacts

This is the private reproduction package for *CES: A Validated, Reproducible, and Scalable Simulator for the Edge-Cloud Continuum*. Use **submission-0.4.0** for the November 2026 manuscript. The tagged checkout contains the compact evidence and figure generators. Two optional downloads provide the frozen simulation engine and the larger network measurement archive. [Versioned release](https://github.com/Future-Computing-Group/ces-fgcs-artifacts/releases/tag/submission-0.4.0)

## Reproduce the submitted results

With repository access, GitHub CLI and Python 3.11 or later, run the following in a fresh directory. The numerical analysis uses the Python standard library. It verifies the evidence hashes and writes six CSV files to a new directory.

```sh
gh repo clone Future-Computing-Group/ces-fgcs-artifacts -- --branch submission-0.4.0
cd ces-fgcs-artifacts
python3 -B manuscript/reproduce.py --out ../ces-tables
```

To also regenerate the five experimental figures, use Python 3.14 on macOS ARM64 or Python 3.12 on Linux amd64 with the pinned plotting dependencies. Fonts can affect the appearance on another system. The seven PDFs supplied with the manuscript are preserved for comparison.

```sh
python3 -m venv ../ces-figure-env
../ces-figure-env/bin/python -m pip install --require-hashes --only-binary=:all: -r manuscript/requirements-figures.txt
../ces-figure-env/bin/python -B manuscript/reproduce.py --figures --out ../ces-figures
```

## Find a result

| Submitted item | Evidence and command | Output or check |
| --- | --- | --- |
| Figures 1–2 and Tables I–V | The two diagrams have editable TeX sources. The notation, systems, workload specifications and measurement designs describe the experiments. The four registered server protocols and network archive give the experimental settings. | [Diagram sources](manuscript/diagrams), [submitted PDFs](manuscript/submitted-figures), [server protocols](manuscript/evidence/server) |
| Table VI, image repeatability | The analysis pairs the original 2,304 ordinary physical traces across eight allocations by schedule and seed and computes the within- and between-allocation standard deviations. | `repeatability.csv`, 24 estimates in microseconds |
| Figure 3 and Table X, server timing | The analysis checks all 360 CES traces against the fixed tolerance and reconstructs the table from worker-group counts and errors. Sojourn ends at application finish. The retrieval column uses the independent replication. The first retrieval cohort and the replication decision are retained alongside it. | `server.csv`, `rq1_server_timing_scatter.pdf`. The p90 sojourn counts are 89, 88, 90 and 82 out of 90 for image, scalar, compression and replicated retrieval. |
| Figures 4–5 and Table XI, network timing | For each sharing rule and worker count, the analysis scores the paired physical and simulated trace percentiles. The spread statistic is the median of five trace medians, each based on six four-request bursts. | `network.csv`, `spread.csv`, `rq1_network_retrieval_percentiles.pdf`, `rq1_network_retrieval_spread.pdf`. Weighted sharing passes all 300 registered retrieval comparisons. |
| Tables VII–IX and XII, cross-environment reproducibility | The RC25 protocol specifies the three configurations. For each configuration, the analysis compares the hashes in all eight run receipts with four archived reference CSVs. The October package provides the original launchers and environments. | `rq2.csv`. The three configurations have 5,817, 5,817 and 18,282 tasks per run, with eight matching runs each. |
| Figures 6–7 and Table XIII, scalability | The analysis uses the Java 17 per-run measurements for CES, PureEdgeSim and EISim, and the 25 eligible Java 21 CES–EdgeCloudSim pairs. It excludes the separate pilot, checks the task counts and computes each baseline’s median wall time divided by the CES median in the same study. | `rq3.csv`, `rq3_ces_vs_pureedgesim.pdf`, `rq3_ces_vs_edgecloudsim.pdf`. At 30,000 devices the ratios are 19.93 and 371.99, respectively. |

## Rerun simulations

The maintained platform is pinned at `46719f40be2adf0daa2724fc685b4203cc648c86`. The study used several earlier implementations. RQ2 used RC25, the two scalability studies used different Java versions, and the network study has its own frozen runtime. [Maintained source](https://github.com/Future-Computing-Group/ces-platform/tree/46719f40be2adf0daa2724fc685b4203cc648c86) · [Study inputs and provenance](manuscript/PROVENANCE.md)

For a small simulation replay, download the **881 KiB manuscript engine** from the private release. The first Maven build downloads the pinned engine dependencies. Use JDK 21, Maven 3.8 or later and Python 3.11 or later. Run from the artifact checkout.

```sh
set -e
gh release download submission-0.4.0 -R Future-Computing-Group/ces-fgcs-artifacts -p 'ces-engine-2026.11.30.tar.gz' -D ..
(cd .. && shasum -a 256 -c ces-fgcs-artifacts/manuscript/engine.sha256)
tar -xzf ../ces-engine-2026.11.30.tar.gz -C ..
cd ../ces-engine-2026.11.30
mvn -B -f ces/pom.xml -Pnative test dependency:copy-dependencies@copy-dependencies
python3 benchmarks/manuscript/replay_retrieval.py --workers 4 --first
```

The example checks one 24-request trace. In the same engine directory, run `python3 benchmarks/manuscript/replay_retrieval.py` for all 75 weighted traces and `python3 benchmarks/manuscript/replay_retrieval.py --sharing equal` for the equal-sharing comparison. The weighted replay checks three ledger hashes per trace. The engine archive also includes the local paired CES–EdgeCloudSim benchmark instructions in `benchmarks/manuscript/scalability/README.md`.

For offline rescoring from **physical network observations and simulation ledgers**, use the 935 MiB archive. From the artifact checkout, run the following in a location with room for extraction. Verification uses the Python standard library. Replay uses Java. The verification command covers nine measured cohorts and 900 comparisons. The paper’s object-retrieval result uses three of those cohorts.

```sh
set -e
gh release download submission-0.4.0 -R Future-Computing-Group/ces-fgcs-artifacts -p 'ces-network-validation-2026.11.28.tar.gz' -D ..
(cd .. && shasum -a 256 -c ces-fgcs-artifacts/manuscript/network.sha256)
tar -xzf ../ces-network-validation-2026.11.28.tar.gz -C ..
cd ../ces-network-validation-2026.11.28
python3 -B release.py verify
python3 -B release.py replay --cohort retrieval-4 --out ../retrieval-4-replay
```

For the original **RC25 environment launchers and Java 17 scalability replays**, download and verify the five-part October release. After extraction, the following commands run from the artifact checkout. Exact historical Java 17 scalability ledger checks require Linux amd64 with Temurin 17.0.15+6. [October download instructions](docs/CLEAN_SUBMISSION.md) · [Replay and staging commands](docs/COMMANDS.md)

```sh
python3 -B reproduce.py replay-rq2 --package-dir ../ces-fgcs-submission-0.3.0 --work-dir ../ces-rc25-replay --target native --java java
```

## Reproduction limits and licenses

The quick analysis reconstructs the submitted results from retained measurements and receipts. Fresh hardware measurements require equivalent Roihu or cPouta resources and a new calibration. The server package includes per-trace CES scores, original source, registered protocols and baseline summaries. The full raw per-task server campaign archives and the Java 21 cluster’s original paired task ledgers are outside this compact distribution. The Java 21 receipts record their audits. Wall times and throughput in the paper come from the original allocations.

Research code, data and figures retain the licenses and attributions in the project notices and the individual archives. Run `python3 -m pip install -r requirements-test.txt` and `python3 -B -m pytest -q` for the artifact tooling tests. [License](LICENSE) · [Notices](NOTICE.md)
