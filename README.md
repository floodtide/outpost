# OUTPOST

OUTPOST is a portable, offline computing, software development, AI inference, and practical knowledge environment. Each USB drive is a complete independent copy.

This Git repository is the source of truth for building, verifying, and recovering those drives. Large models, runtimes, and knowledge files live only on the USB drives.

## Current status

The repository contains the CLI, manifests, tests, and documentation. The two USB drives hold the provisioned offline environment, including Wikipedia nopic.

Inference of Muse and Qwen still needs the 32 GB Apple Silicon Mac. This Intel iMac is used for provisioning and maintenance.

## Requirements

- Two 128 GB USB drives formatted exFAT
- A machine that can mount those drives
- For Muse and Qwen inference: about 32 GB RAM, preferably Apple Silicon
- For Gemma 12B: about 16 GB RAM
- This Intel iMac has 8 GB RAM and is used for provisioning and maintenance, not for 27B/30B inference

## Commands

```bash
python3 outpost.py --help
python3 outpost.py doctor
python3 outpost.py plan
python3 outpost.py provision --dry-run
python3 outpost.py status
python3 outpost.py verify
python3 outpost.py sync --dry-run
python3 outpost.py extract
python3 outpost.py packages
python3 outpost.py index
python3 outpost.py chat muse
python3 outpost.py serve muse
python3 outpost.py code
python3 outpost.py wiki
python3 outpost.py test
python3 outpost.py update --check
python3 outpost.py maintenance
```

See [CLI](docs/CLI.md) for every subcommand and flag. On a clean computer, use `scripts/bootstrap.sh` or `scripts/bootstrap.ps1`.

## Drive names

The original plan used `/Volumes/OUTPOST_A` and `/Volumes/OUTPOST_B`. The currently attached drives are `/Volumes/OUTPOST1` and `/Volumes/OUTPOST2`. OUTPOST detects mounted volumes named `OUTPOST*` and never creates a missing `/Volumes` directory.

## Documentation

- [Quick start](docs/QUICKSTART.md)
- [CLI](docs/CLI.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Maintenance](docs/MAINTENANCE.md)
- [Recovery](docs/RECOVERY.md)
- [Models](docs/MODELS.md)
- [Knowledge](docs/KNOWLEDGE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
