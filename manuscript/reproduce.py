"""Reanalyse the retained evidence for the November 2026 CES manuscript."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import tempfile
from collections import Counter
from pathlib import Path
from statistics import mean, median
from typing import Any

ROOT = Path(__file__).resolve().parent
WORKERS = (1, 2, 4)
COHORTS = {"image": "Image", "scalar": "Scalar arithmetic", "compression": "Compression",
           "object-retrieval": "Retrieval, replication"}
DEVICES = (1000, 5000, 10000, 20000, 30000)
SEEDS = range(20261002, 20261007)
Row = dict[str, Any]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read(path: Path) -> Any:
    content = path.read_bytes()
    if path.suffix == ".gz":
        content = gzip.decompress(content)
    return json.loads(content)


def verify(root: Path) -> None:
    manifest = read(root / "checksums.json")
    for name, expected in manifest.items():
        actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
        require(actual == expected, f"SHA-256 mismatch for {name}")


def server(root: Path) -> list[Row]:
    with (root / "counts-and-errors.csv").open(newline="") as stream:
        counts = list(csv.DictReader(stream))
    rows = []
    for cohort, label in COHORTS.items():
        scores = read(root / cohort / "scores.json.gz")
        review = read(root / cohort / "completion-review.json")["results"]
        cases = scores["cases"]
        require(Counter(c["plan"]["workers"] for c in cases) == dict.fromkeys(WORKERS, 30),
                f"Incomplete server cohort {cohort}")
        for metric, expected in review["CES"]["endpointPassingCounts"].items():
            checks = [case["checks"][metric] for case in cases]
            differences = [abs(c["predictedSeconds"] - c["observedSeconds"]) for c in checks]
            passed = sum(e <= max(.0002, .20 * c["observedSeconds"]) for c, e in zip(checks, differences))
            require(passed == expected, f"CES trace score differs for {cohort} {metric}")
        for model in ("CES", "pureedgesim/occupancy", "pureedgesim/empirical",
                      "edgecloudsim/occupancy", "edgecloudsim/empirical"):
            record = review[model]
            group = [r for r in counts if r["cohort"] == label and r["model"] == model]
            for metric, expected in record["endpointPassingCounts"].items():
                cells = [r for r in group if r["metric"] == metric]
                require(sorted(int(c["workers"]) for c in cells) == list(WORKERS)
                        and all(int(c["traces"]) == 30 for c in cells), "Invalid server design")
                passed = sum(int(c["within_tolerance"]) for c in cells)
                mae = mean(float(c["mae_microseconds"]) for c in cells)
                require(passed == expected and math.isclose(mae, record["maeMicroseconds"][metric]),
                        f"Invalid server summary for {cohort}, {model}, {metric}")
                rows.append(dict(workload=cohort, model=model, metric=metric, passes=passed,
                                 checks=90, percent=100 * passed / 90, mae_us=mae))
            for w in WORKERS:
                passed = sum(int(r["within_tolerance"]) for r in group if int(r["workers"]) == w)
                require(passed == record["workerGroupPassingCounts"][str(w)], "Invalid worker group")
                rows.append(dict(workload=cohort, model=model, metric=f"workers-{w}", passes=passed,
                                 checks=180, percent=100 * passed / 180, mae_us=""))
    return rows


def repeatability(root: Path) -> list[Row]:
    cases = {}
    for a in range(1, 9):
        for c in read(root / f"allocation-{a:02}.json.gz")["cases"]:
            p = c["plan"]
            if p["kind"] == "loaded":
                cases[a, p["workers"], p["load"], p["scenarioId"], p["repetition"]] = c
    require(len(cases) == 2304, "Expected 2,304 ordinary physical traces")
    reference = read(root / "study-result.json")["groups"]
    rows = []
    for w in WORKERS:
        for load in (.3, 1.1):
            scenarios = {s for _, worker, rho, s, _ in cases if (worker, rho) == (w, load)}
            require(len(scenarios) == 12, "Invalid repeatability design")
            within = [(a, x, a, x + 1) for a in range(1, 9) for x in (1, 3)]
            between = [(a, x, a + 1, x) for a in (1, 3, 5, 7) for x in range(1, 5)]
            for metric in ("queue_mean", "execution_mean"):
                for kind, pairs in (("withinAllocation", within), ("betweenAllocations", between)):
                    differences = []
                    for s in scenarios:
                        for a, x, b, y in pairs:
                            left, right = cases[a,w,load,s,x], cases[b,w,load,s,y]
                            require(all(left["plan"][k] == right["plan"][k]
                                        for k in ("seed", "nominalScheduleSha256")), "Unmatched schedules")
                            differences.append((left["metrics"][metric] - right["metrics"][metric]) ** 2)
                    sd = math.sqrt(mean(differences) / 2)
                    expected = reference[f"w{w}/rho{load}"][metric][kind]["pairwiseSDSeconds"]
                    require(math.isclose(sd, expected), "Repeatability SD differs from frozen analysis")
                    rows.append(dict(load=load, workers=w, metric=metric, pairing=kind,
                                     matched_pairs=len(differences), sd_us=sd * 1e6))
    return rows


def network(root: Path) -> tuple[list[Row], list[Row]]:
    scores = read(root / "trace-scores.json")
    rows = []
    for w in WORKERS:
        for sharing in ("weighted", "equal"):
            group = [r for r in scores if (r["workers"], r["sharing"]) == (w, sharing)]
            require(len(group) == len({r["trace"] for r in group}) == 25, "Incomplete network cohort")
            for endpoint in ("endToEnd", "networkTransport"):
                for quantile in ("q50", "q90"):
                    differences, passes = [], 0
                    for row in group:
                        c = row[endpoint][quantile]
                        error = abs(c["physicalSeconds"] - c["simulatedSeconds"])
                        passed = error <= c["toleranceSeconds"]
                        require(passed == c["passed"], "Latency gate differs from frozen score")
                        differences.append(1000 * error)
                        passes += passed
                    rows.append(dict(workers=w, sharing=sharing, endpoint=endpoint, quantile=quantile,
                                     passes=passes, traces=len(group), median_absolute_error_ms=median(differences)))
    spreads = read(root / "trace-spread-ms.json")
    expected = read(root / "spread.json")["cohorts"]
    groups = []
    for w in WORKERS:
        group = [r for r in spreads if r["workers"] == w]
        require(len(group) == len({r["trace"] for r in group}) == 5, "Invalid burst cohort")
        summary = {k: median(r[k] for r in group) for k in ("physical", "weighted", "equal")}
        require(all(math.isclose(v, expected[f"retrieval-{w}"]["spreadMs"][k])
                    for k,v in summary.items()), "Spread differs from frozen result")
        groups.append(dict(workers=w, **summary))
    return rows, groups


def rq2(root: Path) -> list[Row]:
    rows = []
    for case in ("constant-baseline", "temporal-baseline", "temporal-high-load"):
        reference = {}
        for role in ("aggregate", "tasks", "providers", "queue"):
            csv_bytes = gzip.decompress((root / "reference" / case / f"{role}.csv.gz").read_bytes())
            reference[role] = hashlib.sha256(csv_bytes).hexdigest()
        signatures = set()
        for platform in ("native", "docker", "kubernetes", "slurm"):
            for rep in (0, 1):
                receipt = read(root / platform / f"{case}-r{rep}" / "receipt.json")
                require((receipt["case"], receipt["target"], receipt["repetition"], receipt["status"])
                        == (case, platform, rep, "completed"), "Unexpected RC25 receipt")
                hashes = receipt["scientificFiles"]
                require(set(hashes) == {"aggregate", "tasks", "providers", "queue"}, "Invalid file set")
                require(all(hashes[k]["sha256"] == digest for k, digest in reference.items()),
                        f"Archived CSV differs from {platform} {case} run {rep}")
                signatures.add((receipt["tasks"], *(hashes[k]["sha256"] for k in sorted(hashes))))
        require(len(signatures) == 1, f"RC25 hashes or task counts differ for {case}")
        rows.append(dict(configuration=case, tasks=signatures.pop()[0], matching_runs=8, csvs_per_run=4))
    return rows


def scalability(root: Path) -> list[Row]:
    with (root / "java17.csv").open(newline="") as stream:
        historical = {(int(r["devices"]), r["simulator"]): r for r in csv.DictReader(stream)}
    with (root / "java17-runs.csv").open(newline="") as stream:
        runs = list(csv.DictReader(stream))
    pilot = read(root / "java21/pilot/receipt.json")
    require(pilot["status"] == "PASS" and pilot["seed"] not in SEEDS, "Invalid excluded pilot")
    rows = []
    for level, n in enumerate(DEVICES):
        for role in ("ces", "pureedgesim", "eisim"):
            r = historical[n, role]
            require(int(r["runs"]) == 5 and float(r["successRate"]) == 1, "Invalid Java 17 summary")
            group = [c for c in runs if c["simulator"] == role and int(c["devices"]) == n]
            require(sorted(int(c["seed"]) for c in group) == list(SEEDS), "Invalid Java 17 seed set")
            require(all(int(c["successfulTasks"]) == int(c["generatedTasks"]) > 0 for c in group),
                    "Incomplete Java 17 accounting")
            times = [float(c["externalWallSeconds"]) for c in group]
            rates = [int(c["successfulTasks"]) / float(c["externalWallSeconds"]) for c in group]
            require(math.isclose(median(times), float(r["externalWallSecondsMedian"]))
                    and math.isclose(median(rates), float(r["tasksPerExternalSecondMedian"])),
                    "Java 17 timing or throughput differs from frozen analysis")
            rows.append(dict(java=17, devices=n, role=role, seeds=5, median_s=median(times),
                             min_s=min(times), max_s=max(times), throughput=median(rates)))
        arms: dict[str, list[Row]] = {"ces": [], "edgecloudsim": []}
        for rep, seed in enumerate(SEEDS):
            r = read(root / f"java21/d{n:05}-s{seed}/receipt.json")
            order = list(arms) if (level + rep) % 2 == 0 else list(reversed(arms))
            require((r["devices"], r["seed"], r["status"], r["order"]) == (n, seed, "PASS", order)
                    and all(r[k] == pilot[k] for k in ("java", "bundleSha256", "sifSha256")), "Invalid pair")
            for role, samples in arms.items():
                arm = r["arms"][role]
                require(arm["tasks"] == r["audit"]["matchedTasks"] > 0 and math.isfinite(arm["wallSeconds"])
                        and arm["wallSeconds"] > 0, "Invalid arm")
                samples.append(arm)
        for role, samples in arms.items():
            times = [r["wallSeconds"] for r in samples]
            rows.append(dict(java=21, devices=n, role=role, seeds=5, median_s=median(times), min_s=min(times),
                             max_s=max(times), throughput=median(r["tasks"]/r["wallSeconds"] for r in samples)))
    refs = {(r["java"], r["devices"]): r["median_s"] for r in rows if r["role"] == "ces"}
    for r in rows:
        r["wall_ratio_to_ces"] = r["median_s"] / refs[r["java"], r["devices"]]
    return rows


def figures(root: Path, out: Path, scale: list[Row], spread: list[Row]) -> None:
    from plots import network, scalability, server
    server.configure_style()
    server.make_scatter_figure(root / "server", out)
    network.configure_style()
    scores = read(root / "network/trace-scores.json")
    weighted = {w: [r for r in scores if r["workers"] == w and r["sharing"] == "weighted"] for w in WORKERS}
    network.save(network.percentile_figure(weighted), "percentiles", out)
    cohorts = {f'retrieval-{r["workers"]}': {"spreadMs": r} for r in spread}
    network.save(network.spread_figure({"cohorts": cohorts}), "spread", out)
    stats = {(r["java"], r["devices"], r["role"]): (r["median_s"], r["min_s"], r["max_s"]) for r in scale}
    def pairs(java: int, role: str) -> dict:
        return {n: (stats[java,n,"ces"], stats[java,n,role]) for n in DEVICES}
    scalability.render(pairs(17, "pureedgesim"), pairs(21, "edgecloudsim"), out)


def run(out: Path, plot: bool = False) -> None:
    verify(ROOT)
    root = ROOT / "evidence"
    latency, spread = network(root / "network")
    scale = scalability(root / "rq3")
    tables = {"server": server(root / "server"), "repeatability": repeatability(root / "repeatability"),
              "network": latency, "spread": spread, "rq2": rq2(root / "rq2"), "rq3": scale}
    out = out.resolve()
    require(not out.exists(), "Use a fresh output directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "results"
        stage.mkdir()
        for name, records in tables.items():
            with (stage / f"{name}.csv").open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
        if plot:
            figures(root, stage, scale, spread)
        stage.rename(out)
    print(f"Verified the manuscript evidence and wrote the results to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New results directory")
    parser.add_argument("--figures", action="store_true", help="Render figures 3 through 7 using Matplotlib")
    args = parser.parse_args()
    run(args.out, args.figures)
