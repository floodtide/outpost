# Quick start

1. Attach one OUTPOST drive. Confirm it mounts, for example `/Volumes/OUTPOST1`.
2. Read `OUTPOST/START_HERE.txt`.
3. If Python 3 is available:

```bash
cd /Volumes/OUTPOST1/OUTPOST/project
python3 outpost.py doctor
python3 outpost.py status
```

4. If Python is not available:

```bash
sh /Volumes/OUTPOST1/OUTPOST/scripts/bootstrap.sh doctor
```

5. Extract portable runtimes for this computer:

```bash
python3 outpost.py extract
```

6. Start the fallback model on a low-memory machine, or Muse on a 32 GB Apple Silicon Mac:

```bash
python3 outpost.py serve gemma
python3 outpost.py serve muse
```

7. Open `http://127.0.0.1:8080` for the bundled llama.cpp browser interface.

Command-line chat:

```bash
python3 outpost.py chat muse
python3 outpost.py chat qwen
python3 outpost.py chat gemma
```

OpenCode, after `extract` and `serve`:

```bash
python3 outpost.py code
python3 outpost.py code --model qwen
```

Every subcommand is listed in [CLI](CLI.md).

## Create a Python project offline

Extract the portable Python runtime for this computer into a local working directory, then:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --no-index --find-links /Volumes/OUTPOST1/OUTPOST/packages/python requests pytest
```

## Create a Node project offline

```bash
export PATH="/path/to/extracted/node/bin:$PATH"
npm install --offline --cache /Volumes/OUTPOST1/OUTPOST/packages/node/npm-cache
```

Run `python3 outpost.py extract` first so the portable Node.js runtime is available in the local working directory.
