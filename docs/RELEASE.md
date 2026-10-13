# FGCS paper artifact freeze and release checklist

Updated: 2026-10-13 (Europe/Helsinki).

`ces-platform` is the source of truth for maintained software. This repository
owns paper reproduction and its versioned evidence mapping. Follow the
[repository workflow](https://github.com/Future-Computing-Group/ces-platform/blob/master/docs/REPOSITORY_WORKFLOW.md)
for software changes. The internal research workspace assembles candidates and
maintains the manuscript; it is not a second maintained platform repository.

The checklist below is a release gate, not an executed validation receipt.
Current coverage and remaining limits are in [COVERAGE.md](COVERAGE.md).
Candidate 0.1.3 and the recovered supplementary runtimes are not yet a public
deposit. The manuscript snapshot is not editorially final. Consult the latest
coverage and receipts rather than interpreting earlier preparation notes as
final completion.

## 1. Agree the submission scope and identities

- [ ] Select the exact manuscript revision and record its source commit and
      source/PDF hashes. Finalize corrections, calibration accounting,
      declarations and the data/software availability statement.
- [ ] For every paper result, map the measurement contract, configuration,
      calibration/holdout identities, seeds, raw records, analysis source,
      expected outputs and actual campaign source/runtime identities. Keep
      failed gates and exclusions visible. Do not change endpoints or acceptance
      criteria to make a replay pass.
- [ ] Record the maintained platform release tag and full commit SHA separately
      from historical campaign commits, source/class manifests, native JARs,
      OCI digests and SIF checksums. A cleaned current build is not evidence of
      historical equivalence.
- [ ] Fix any missing fundamental model, measurement contract or target-system
      assumption before dependent validation. Document the evidence and obtain
      the author's concrete scientific decision; routine packaging choices do
      not need repeated confirmation.

## 2. Assemble a new immutable candidate

- [ ] Consolidate the required raw records and supplementary recovered runtimes,
      input archives, locks and receipts. Supply exact runtimes or tested rebuild
      routes for every claimed replay. Review [CONTENTS.md](CONTENTS.md) and
      [RUNTIME_REPLAY.md](RUNTIME_REPLAY.md).
- [ ] Test portable physical acquisition instructions. State unavailable
      infrastructure and boundaries explicitly; stored-data reanalysis and
      simulator replay do not constitute new physical measurements.
- [ ] Review redistribution of data, third-party code, binaries, images,
      compilers and dependency payloads. Preserve required notices. Remove
      nonessential private metadata only through a new public export with
      provenance and functional identities; never edit sealed evidence in place.
- [ ] Assign a new package version when contents change. Build without replacing
      an existing candidate. Pin each distributed payload's filename, byte count
      and SHA-256, plus the package manifest, runner and manuscript identities.
      Keep large payloads outside Git. Supplementary payloads need their own
      versioned identities and access instructions.

## 3. Validate the candidate before deposition

- [ ] Run launcher/integrity tests with `python3 -B -m pytest -q` after installing
      `requirements-test.txt` in an isolated environment. Verify all manifests
      and inputs before executing downstream tools; stop on any failed gate.
- [ ] Use a clean checkout, fresh extraction and fresh output directory to run
      the documented complete reproduction workflow with locked dependencies.
      Run `all`, manuscript compilation and the claimed replay stages using
      [COMMANDS.md](COMMANDS.md) and [RUNTIME_REPLAY.md](RUNTIME_REPLAY.md).
- [ ] Check numerical claims, figures and scientific output identities against
      the frozen expectations. Record each replay's target, runtime identity,
      command, environment and receipt. Deterministic ledger/CSV equality and
      performance measurements have separate contracts; do not require identical
      host timings or infer them from output hashes.
- [ ] Inspect the final compiled paper for equations, table layout, text overflow
      and consistency with verified results. Review the actual submitted PDF.
- [ ] Update coverage and retain portable receipts, skipped checks and limits.
      If a verified cache is reused, disclose that fact and its integrity checks;
      do not describe it as a fresh extraction or new measurement. Resolve
      failures before moving to deposition, or narrow the stated supported scope.

## 4. Deposit and verify public access

- [ ] Deposit the verified package and required supplementary payloads in a
      persistent versioned archive. Record the exact version-specific DOI, not
      only a concept DOI covering changing versions.
- [ ] Put the real archive URL, bytes, SHA-256, manifest/runner identities and
      DOI in `artifact-release.json`; verify its manuscript and software fields.
      Update runtime download instructions/manifests, `CITATION.cff`, README and
      release notes. Do not fabricate metadata or claim unavailable downloads.
- [ ] From a clean checkout and empty cache, retrieve the deposited files using
      documented public instructions and run the claimed reproduction workflow.
      Check downloaded bytes/hashes against the candidate and retain receipts.
      Test access without author credentials or private filesystem paths.
- [ ] Update the submitted manuscript's availability statement to cite the exact
      archived artifact version and relevant software identities. If this changes
      the manuscript included in the package, rebuild and revalidate a successor
      package before final publication. Keep the final submitted PDF/hash mapping
      explicit; never silently replace a published archive.

## 5. Tag, release and submit

- [ ] Commit the reviewed artifact entry point, manifests, documentation and
      validation receipts. Record its full commit SHA and the manuscript/package
      mapping in the release record. The record can live in release notes so it
      does not require a commit to contain its own SHA.
- [ ] Create an annotated paper tag, for example `fgcs-submission-v1.0.0`, at
      that commit. Create a GitHub Release linking the exact DOI/deposit and
      explaining scope, prerequisites, validation and limits. The platform has
      its own release sequence; matching version numbers are unnecessary.
- [ ] Verify that both cited repositories and all required deposits are visible
      to reviewers, and that the tag resolves to the recorded commit. Do not
      change visibility, publish runtimes or deposit data implicitly as part of
      editing documentation.
- [ ] Record the submission date, submitted manuscript hash/revision, artifact
      tag/commit/DOI and maintained platform tag/commit, along with campaign
      identities and receipts, in the private research workspace.

## Corrections and later development

Never move or reuse a cited tag, overwrite a sealed package, or silently change
scientific inputs. Publish a new artifact version for file corrections and state
whether numerical results or conclusions change. Journal revisions with changed
files get a new artifact release; preserve the original submission version.
Metadata-only corrections must follow the archive's rules and remain documented.

Continue software development in `ces-platform`; a later platform release alone
does not update this paper's pinned evidence. Update the artifact repository when
its reproduction workflow or evidence mapping changes. Archive the exact final
artifact commit too if a durable copy of the launcher is needed; record that
archive separately from the large evidence deposit.
