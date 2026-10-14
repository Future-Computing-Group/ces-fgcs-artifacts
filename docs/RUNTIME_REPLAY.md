# Runtime replays

For the clean submission, use `reproduce.py COMMAND --package-dir /path/to/package`. The package README and `docs/RUNTIME_REPLAY.md` contain the full instructions for the five-library runtime, installed Java, Docker/Kubernetes recipes and all three simulation matrices.

The selected clean package is pinned by `submission-release.json`. It preserves the original scientific inputs and output contracts. Original timing/RSS remain the paper evidence, and the exact RQ3 byte checks use Linux amd64/Temurin 17.0.15+6.

[Historical full-bundle commands](HISTORICAL_RUNTIME_REPLAY_0.1.3.md) are retained for the private 0.1.3 backups. They require the large recovered Docker/SIF images and archived classpaths; they are not the minimal submission workflow.
