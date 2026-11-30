# Reproduction coverage (October 2026 candidate)

These notes describe the October candidate at the time it was prepared. See the [current manuscript guide](../README.md) and [public archive](https://doi.org/10.5281/zenodo.24696269) for version 0.4.0.

Updated 2026-10-13. Scientific models, endpoints, and acceptance contracts remain frozen.

| Activity | Current status |
|---|---|
| Archive and file integrity | Implemented and previously verified. |
| Eleven retained-data analyses | Verified; numerical claims regenerated and checked. |
| Scientific figures | Ten PDF figures regenerated, with accompanying data and manifests. |
| Manuscript build | Verified draft compilation; author corrections/declarations remain. |
| Six native RQ2 cases | Verified with 24/24 scientific CSV hash comparisons. |
| Four-target RQ2 runtime validation | Verified: native, Docker, Kubernetes and Slurm; six cases and 24 scientific CSV hashes per target. |
| Selected RQ1 Java configurations | All 9,120 retained configurations replayed; every task-ledger SHA-256 matches. Independent source rebuild also matched all 9,120 retained task ledgers. |
| Native RQ3 scalability | All 60 cases validated; task-ledger bytes match the original campaign. Host timing/memory remain separate. |
| RQ3 cross-simulator comparison | All 75 original cells pass scientific counts; all 25 CES task ledgers match exactly and all 25 PureEdgeSim cache gates pass. Independent correctness runs do not replace benchmark timings. |
| New physical measurements | Original protocols retained; portable acquisition instructions remain incomplete. |
| Original RQ3 raw-output recovery | Complete: 1,535 original files from all 60 native and 75 comparison cases recovered; all archive files verified. |
| Public artifact deposit | No public URL or DOI assigned; redistribution review pending. |

All four RQ1 workloads are represented for both measured domains. Timing and capacity each have 240 holdouts per domain; their 60 added object-retrieval observations are shared across endpoint families. Communication has 360 holdouts per domain. Distinct accepted calibration contains 600 traces (14,400 tasks) per domain, excluding preliminary measurements and failed attempts. The frozen manuscript still needs its calibration accounting corrected.

Physical validation is limited to calibrated workloads and conditions. Static loopback-shaped communication does not establish fidelity for arbitrary networks. RQ3 complete wall time, internal execution time, and memory are separate metrics. Timing measurements on another host should not be expected to reproduce identical performance numbers.

The maintained GUI supports fewer calibrated options than the direct Java configuration. The paper experiments use their recorded direct configuration and historical implementations. No model, endpoint, or acceptance rule was changed by packaging.
