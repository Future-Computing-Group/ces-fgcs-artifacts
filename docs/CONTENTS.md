# Package contents and identities (October 2026 candidate)

These notes describe the October candidate at the time it was prepared. See the [current manuscript guide](../README.md) and [public archive](https://doi.org/10.5281/zenodo.24696269) for version 0.4.0.

The Git repository contains the launcher, release record, analysis dependency lock, tests, documentation, expected numerical claims, and a summary of prior verification. Gigabyte evidence and runtime archives stay in the selected external package.

Candidate 0.1.3 contains the unchanged evidence archive 1.2.0, current scientific plot generators and exports, manuscript source and used assets, a working-source freeze, and the original RC25 native runtime. Its manifest lists and hashes every included file. `release.json`, `FEATURE_FREEZE.json`, `CAMPAIGN_IDENTITIES.json`, and `NATIVE_RUNTIME.json` explain each identity. Source snapshots preserve the recorded code; they are not a claim that the cleaned platform commit generated every result.

| Component | Identity |
|---|---|
| Publication ZIP | SHA-256 `391631086fbbd1469562a3d9fff8d4e579a4453d4872363262d9f66e0360dcf5` |
| Evidence 1.2.0 archive | SHA-256 `da7916e7a494181c6972435c8469b786ba3083bd8f2745042c7719b2fecbfe46` |
| RQ2 source | Commit `14c273e031477e30f086e1a732c6a1ddfe8972fe` |
| RQ2 OCI runtime | Digest `fcc694c265c9f24cf705ddd2f75dc7ffc289362ae70a636cb7cab1bc09c5d4e1` |
| RQ3 scalability source | Commit `c19de4c4ac27b92ff0ff6bb77781d4c13f9564de` |
| RQ3 scalability JAR | SHA-256 `4c08c99287775203d12770cf183c05b2896bbf5b28541e63e5e6ea3730e8afda` |
| Cleaned maintained platform | Commit `d88e52023f0fd1af7db80c2e9393774af05f008d` |

The original evidence manifest has 169,105 file entries. It contains calibration/holdout records, RQ2 execution evidence, scalability and comparison summaries, historical source and analysis tools, and protocol/launch records. `expected/claims.json` is a convenience copy of the original expected claims, linked by `expected/provenance.json`; the scientific runner compares against the verified original evidence itself.

Checksums establish byte identity against this repository's release record. They do not establish a signature, public availability, scientific validity outside the documented scope, or permission to redistribute a component.
