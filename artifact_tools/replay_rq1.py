"""Validate all retained RQ1 Java ledgers on Linux with the recovered Apptainer runtime."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any

from artifact_tools.runtime_replay import digest, replay_case

PLAN_SHA256 = "e0d52fbac61db301609ce8cb3426b1a393bfc9d6c731ba55c8e0ab92248e6084"
CLASS_SHA256 = "961cc649a0d109768f473fb911dcb449f246b6a41b570e11bddc030206222672"
SIF_SHA256 = "85249349acacf9c7ba1d2d986d9919521ed5b66cf83f331e79f8ed138fe0918c"


def verify_inputs(root: Path, *, native: bool = False) -> list[dict[str, Any]]:
    plan = root / "rq1-inputs/cases.json"
    if digest(plan) != PLAN_SHA256 or (not native and digest(root / "rc25.sif") != SIF_SHA256):
        raise ValueError("RQ1 plan or SIF identity differs")
    classes = root / "communication"
    tree = hashlib.sha256()
    files = sorted((path for path in classes.rglob("*.class") if not path.name.startswith("._")),
                   key=lambda path: path.relative_to(classes).as_posix())
    for path in files:
        if path.is_symlink():
            raise ValueError("Class links are unsupported")
        tree.update(path.relative_to(classes).as_posix().encode() + b"\0")
        tree.update(path.read_bytes())
    if len(files) != 156 or tree.hexdigest() != CLASS_SHA256:
        raise ValueError("RQ1 calibrated class tree differs")
    cases = json.loads(plan.read_text())
    if len(cases) != 9120:
        raise ValueError("RQ1 plan is incomplete")
    for case in cases:
        config = root / "rq1-inputs/configs" / (case["id"] + ".json")
        if digest(config) != case["configSha256"]:
            raise ValueError("RQ1 configuration differs: " + case["id"])
    return cases


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Fresh verified runtime-stage directory")
    parser.add_argument("--java", help="Use an installed Java executable and external locked libraries")
    parser.add_argument("--lib-dir", type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    cases = verify_inputs(root, native=args.java is not None)
    if args.java:
        from artifact_tools.runtime_stage import verify_stage
        verify_stage(root)
        if args.lib_dir is None: parser.error("Native replay requires --lib-dir")
        from artifact_tools.dependency_bootstrap import bootstrap
        bootstrap(root / "dependencies.lock.json", args.lib_dir)
        java = shutil.which(args.java)
        if java is None: raise ValueError("Java executable unavailable")
    output = root / "rq1-all-retained-replay"
    output.mkdir(exist_ok=False)
    receipts: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="ces-rq1-replay-", dir=os.environ.get("TMPDIR")) as directory:
        scratch = Path(directory)
        prefix = ["apptainer", "exec", "--cleanenv", "--bind", f"{root}:{root}",
                  "--bind", f"{scratch}:{scratch}", str(root / "rc25.sif"), "java", "-Xmx256m",
                  "-XX:ActiveProcessorCount=1", "-XX:+UseSerialGC"]
        if args.java:
            prefix = [java, "-Xmx256m", "-XX:ActiveProcessorCount=1", "-XX:+UseSerialGC"]
        classpath = f"{root}/communication:{args.lib_dir.resolve()}/*" if args.java else f"{root}/communication:/app/lib/*"
        def execute(case: dict[str, Any]) -> dict[str, Any]:
            config = root / "rq1-inputs/configs" / (case["id"] + ".json")
            destination = scratch / case["id"]
            try:
                receipt = replay_case(config, case["expectedLedgerSha256"], destination, prefix,
                                      classpath)
                if receipt["configSha256"] != case["configSha256"]:
                    raise ValueError("RQ1 input changed during execution")
            except BaseException:
                if destination.exists():
                    shutil.copytree(destination, output / ("failed-" + case["id"]))
                raise
            result = {**case, "actualLedgerSha256": receipt["actualLedgerSha256"], "status": "PASS"}
            shutil.rmtree(destination)
            return result
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(execute, case) for case in cases]
            for future in as_completed(futures):
                try:
                    receipts.append(future.result())
                except BaseException:
                    for pending in futures:
                        pending.cancel()
                    raise
                if len(receipts) % 100 == 0:
                    print(f"verified {len(receipts)} of {len(cases)}", flush=True)
    receipt = {"status": "PASS", "cases": len(receipts), "exactTaskLedgerMatches": len(receipts),
               "classTreeSha256": CLASS_SHA256, "sifSha256": None if args.java else SIF_SHA256, "transport": "installed Java" if args.java else "historical Apptainer",
               "scope": "All selected Java configurations; no new physical measurements",
               "receipts": sorted(receipts, key=lambda case: case["id"])}
    (output / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
