# Submission package

Version 0.3.0 is the verified private submission candidate. The release contains the sealed package ZIP in five parts and a checksum file. Large data stays in release assets; Git contains the reproduction tools, documentation and pinned package identity.

## Download and verify

From the repository root, with GitHub CLI authenticated to an account that can access this private repository:

```sh
mkdir ../ces-submission-download
cd ../ces-submission-download
gh release download submission-0.3.0 --repo Future-Computing-Group/ces-fgcs-artifacts --pattern 'ces-fgcs-submission-0.3.0.zip.part*' --pattern 'submission-0.3.0.sha256'
# Check every part before reassembling; stop if any command fails.
set -e
sed '/  ces-fgcs-submission-0.3.0.zip$/d' submission-0.3.0.sha256 | shasum -a 256 -c -
cat ces-fgcs-submission-0.3.0.zip.part001 ces-fgcs-submission-0.3.0.zip.part002 ces-fgcs-submission-0.3.0.zip.part003 ces-fgcs-submission-0.3.0.zip.part004 ces-fgcs-submission-0.3.0.zip.part005 > ces-fgcs-submission-0.3.0.zip
# Compare against the checksum committed in the repository as well.
sed -n '/  ces-fgcs-submission-0.3.0.zip$/p' ../ces-fgcs-artifacts/submission-0.3.0.sha256 | shasum -a 256 -c -
unzip -q ces-fgcs-submission-0.3.0.zip -d ..
cd ../ces-fgcs-artifacts
python3 -B reproduce.py submission-verify --package-dir ../ces-fgcs-submission-0.3.0
```

These commands require about 14 GiB for the downloaded parts, assembled ZIP and extracted package, before analysis outputs. After successful verification, downloaded parts can be deleted. Both repositories and release assets remain private; access can be granted later without changing the package.

## Reproduction contract

Use repository `reproduce.py COMMAND --package-dir ../ces-fgcs-submission-0.3.0` or the package's root `reproduce.py`. The repository checks the selected launcher and manifest hashes before execution. Runtime staging and source builds use separate work directories; staged inputs and external dependencies receive hash checks.

The package preserves measurement CSVs, accepted raw RQ3 results and frozen implementations. All required checks passed; see [the verification report](../validation/minimal-submission-2026-10-14.json). Exact RQ3 ledger replay uses Linux amd64/Temurin 17.0.15+6. The macOS/Corretto 21.0.4 RQ3 probe did not match ledger bytes. Original timings remain the paper evidence, and physical measurements have not been reacquired.

CC BY 4.0 is approved for author-created data and figures. GPL and upstream software notices, plotting-font notices and manuscript-style notices remain. Five Java runtime libraries, fourteen build APIs and eleven Python dependencies are downloaded from their publishers with pinned hashes. No FFmpeg, MKL, unused native libraries, container binaries or offline wheels are distributed. Complete historical bundles remain private backups.
