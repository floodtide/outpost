# Architecture

OUTPOST has two layers.

The Git repository contains the CLI, manifests, tests, and documentation. It is small enough to keep on the local disk.

Each USB drive contains `OUTPOST/`, a complete copy of models, runtimes, tools, packages, knowledge, and a snapshot of the project source. The two drives are redundant. They are not combined into a larger volume.

## CLI

`outpost.py` is the operator interface. See [CLI](CLI.md) for every subcommand. It dispatches to small Python modules:

- `src/drives.py` finds and validates mounted exFAT USB volumes
- `src/download.py` streams files to the primary drive with resume and retries
- `src/verify.py` checks size and SHA-256
- `src/sync.py` copies only verified files to the other drive
- `src/inference.py` launches one llama.cpp model at a time
- `src/maintenance.py` implements doctor, plan, status, provision, and monthly maintenance

## Platforms

Inference and runtimes are stored for:

- macOS Apple Silicon
- macOS Intel
- Windows x64
- Linux x64

Official llama.cpp nightlies currently publish macOS Apple Silicon builds, not Intel Mac builds. Intel Macs use the last official macos-x64 binary. The llama.cpp source archive is optional.

## exFAT

exFAT does not preserve Unix permissions, executable bits, or reliable symbolic links. Portable runtimes stay in archives on the drive and are extracted to a local working directory when needed. Large models and ZIM files are read directly from the drive.
