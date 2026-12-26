# Command line

Run the CLI from the repository root, or from a drive snapshot:

```bash
cd /Volumes/OUTPOST1/OUTPOST/project
python3 outpost.py --help
python3 outpost.py --version
python3 outpost.py <command> --help
```

On a machine without Python, use `scripts/bootstrap.sh` or `scripts/bootstrap.ps1` with the same subcommand names.

Most commands need at least one mounted OUTPOST drive. `provision` and a full `sync` need both drives.

## Inspect and plan

```bash
python3 outpost.py doctor
python3 outpost.py plan
python3 outpost.py status
```

- `doctor` reports the host, RAM, Python, mounted OUTPOST volumes, and manifest checks.
- `plan` lists pinned downloads, sources, versions, and storage requirements.
- `status` shows the inventory of the attached drives.

## Build and repair the drives

```bash
python3 outpost.py provision --dry-run
python3 outpost.py provision --yes
python3 outpost.py provision --yes --include-optional
python3 outpost.py verify
python3 outpost.py verify --quick
python3 outpost.py sync --dry-run
python3 outpost.py sync
```

- `provision` creates the drive layout, downloads missing assets to the primary drive, and copies verified files to the replica. Review `plan` first. `--yes` confirms writes and downloads. `--include-optional` also fetches optional assets such as the llama.cpp source archive.
- `verify` checks presence, size, and SHA-256. `--quick` checks presence and size only.
- `sync` copies verified files from a healthy drive to the other drive.

## Local runtimes and packages

```bash
python3 outpost.py extract
python3 outpost.py packages --dry-run
python3 outpost.py packages
python3 outpost.py index
```

- `extract` unpacks llama.cpp, Python, Node.js, SQLite, Kiwix, OpenCode, and the llama.cpp web UI for this computer into the local working directory. Run this after attaching a drive on a new machine.
- `packages` builds the offline Python wheelhouse and Node package cache on the drive.
- `index` writes the local knowledge index.

## Models

```bash
python3 outpost.py chat muse
python3 outpost.py chat qwen
python3 outpost.py chat gemma
python3 outpost.py serve muse
python3 outpost.py serve qwen
python3 outpost.py serve gemma
```

`chat` starts interactive llama.cpp chat. `serve` starts llama-server on localhost and prints the command-line chat commands plus the web chat link, `http://127.0.0.1:8080`.

Shared flags:

- `--ctx` sets the context size
- `--ngl` sets the number of GPU layers
- `--drive` selects a drive name or mount path

`serve` also accepts `--host` and `--port`. The host must be `127.0.0.1`, `localhost`, or `::1`.

Load one model at a time. Stop `chat` or `serve` before starting another model. Muse and Qwen need about 32 GB RAM. Gemma is the smaller fallback.

## OpenCode

Extract the portable tools, start the local model server, then launch OpenCode:

```bash
python3 outpost.py extract
python3 outpost.py serve muse
python3 outpost.py code
python3 outpost.py code --model qwen
```

`code` uses the isolated OpenCode config on the drive and talks to `http://127.0.0.1:8080/v1`. The default model is `muse`. `--model` can be `muse`, `qwen`, or `gemma`. Start `serve` with the same model first. If that model is not being served, `code` exits with a message that names the matching `serve` command. OpenCode is configured with the context size currently served by llama.cpp.

OpenCode uses the current working directory as its workspace. Start `serve` from `OUTPOST/project`, then `cd` to the project you want to edit and run `outpost.py code` by full path. On a 32 GB Apple Silicon Mac, give Muse one small coding task at a time. See [Models](MODELS.md).

## Wikipedia

```bash
python3 outpost.py wiki
python3 outpost.py wiki --drive OUTPOST1
```

`wiki` serves the offline Wikipedia ZIM with Kiwix at `http://127.0.0.1:8081`.

## Tests, updates, and maintenance

```bash
python3 outpost.py test
python3 outpost.py update --check
python3 outpost.py update --apply
python3 outpost.py maintenance
```

- `test` runs the automated test suite.
- `update` requires `--check` or `--apply`. Both currently report pinned versions. `--apply` does not replace models.
- `maintenance` runs the monthly workflow: doctor, status, verify, tests, and an update check.
