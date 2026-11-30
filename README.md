# Reproduce the CES paper

This repository contains the measurements and analysis code for *CES: A Validated, Reproducible, and Scalable Simulator for the Edge-Cloud Continuum*. Use it to check how closely CES matches physical servers and networks, whether runs agree across computing environments, and how runtime changes as the number of devices grows.

The public archive includes the exact files for version **0.4.0**, the simulator source used in the experiments, and the network measurements. Cite the [Zenodo record (DOI 10.5281/zenodo.24696269)](https://doi.org/10.5281/zenodo.24696269).

## Reproduce the tables

With Git and Python 3.11 or later, run the following. The script checks the archived files against their SHA-256 hashes and writes six CSVs to a new directory. It uses only the Python standard library.

```sh
git clone https://github.com/Future-Computing-Group/ces-fgcs-artifacts.git
cd ces-fgcs-artifacts
python3 manuscript/reproduce.py --out ../ces-tables
```

| What the paper measures | Where it appears | Output |
| --- | --- | --- |
| Timing variation when the same image workload runs again on physical hardware | Table VI | `repeatability.csv` |
| Predicted and measured server timing across four workloads | Figure 3, Table X | `server.csv` |
| End-to-end latency and the time between the first and last response in a burst | Figures 4–5, Table XI | `network.csv`, `spread.csv` |
| Whether identical configurations produce identical files on native, Docker, Kubernetes and Slurm runs | Table XII | `rq2.csv` |
| Wall time, throughput and speedup as the simulation grows to 30,000 devices | Figures 6–7, Table XIII | `rq3.csv` |

For a quick check, Figure 3 has **349 of 360** traces within tolerance for the 90th percentile of server sojourn time. Its object-retrieval panel uses the independent replication. At 30,000 devices, the speedups are **19.93×** over PureEdgeSim and **371.99×** over EdgeCloudSim. Each comparison uses CES timings from the same study. [Measurement sources and cohort selection](manuscript/PROVENANCE.md)

## Regenerate the figures

From the repository directory, use Python 3.14 on macOS ARM64 or Python 3.12 on Linux amd64 for the pinned plotting dependencies. This writes the six tables and five experimental figures to a fresh directory. [Figures supplied with the manuscript](manuscript/submitted-figures)

```sh
python3 -m venv ../ces-figure-env
../ces-figure-env/bin/python -m pip install --require-hashes --only-binary=:all: -r manuscript/requirements-figures.txt
../ces-figure-env/bin/python manuscript/reproduce.py --figures --out ../ces-figures
```

## Rerun the network simulations

To reproduce the weighted and equal bandwidth-sharing comparisons in Table XI, download the [manuscript engine](https://zenodo.org/records/24696269/files/ces-engine-2026.11.30.tar.gz) into the repository directory. With JDK 21 and Maven 3.8 or later, run:

```sh
shasum -a 256 -c manuscript/engine.sha256 &&
tar -xzf ces-engine-2026.11.30.tar.gz &&
cd ces-engine-2026.11.30 &&
mvn -B -f ces/pom.xml -Pnative test dependency:copy-dependencies@copy-dependencies &&
python3 benchmarks/manuscript/replay_retrieval.py &&
python3 benchmarks/manuscript/replay_retrieval.py --sharing equal
```

Each sharing rule runs 75 object-retrieval traces across one, two and four workers. The weighted run also checks 225 output files against their recorded hashes. The separate [network archive](https://zenodo.org/records/24696269/files/ces-network-validation-2026.11.28.tar.gz) contains the physical measurements and simulation outputs. The paper’s scalability timings come from the original cluster runs. The compact package includes the Java 21 task-audit records and server timing summaries. Full per-task server archives and the original Java 21 task ledgers are held separately.

Author-created measurements and figures use CC BY 4.0. Reproduction tools use GPL-3.0. [License and third-party notices](NOTICE.md)
