# Models

| ID | Model | File | Size | License |
| --- | --- | --- | --- | --- |
| muse | Muse Glimmer 1.5 30B | `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` plus vision projector | 15.69 GB + 1.66 GB | Apache-2.0 |
| qwen | Qwen 3.8 27B | `Qwen3.8-27B-UD-Q4_K_M.gguf` | 16.56 GB | Apache-2.0 |
| gemma | Gemma 4 12B Instruct | `gemma-4-12b-it-Q4_K_M.gguf` | 7.12 GB | Apache-2.0 |

Launch:

```bash
python3 outpost.py chat muse
python3 outpost.py serve qwen
python3 outpost.py chat gemma
python3 outpost.py code
python3 outpost.py code --model qwen
```

`code` launches OpenCode against a model already started with `serve`.

Only one model is loaded at a time. Stop `chat` or `serve` before starting another model. Context size defaults to 32768 tokens on a 32 GB machine, 4096 on 16 GB, and 2048 on 8 GB. Override with `--ctx` and `--ngl`. OpenCode reads the live server context size, so `serve --ctx` and the coding agent stay aligned.

The DFlash speculative decoding file for Muse is intentionally omitted from version one.

## Coding on a 32 GB Apple Silicon Mac

Use Muse for local coding. Qwen 3.8 27B is a similar-size general model, so it is not a large speed upgrade. Gemma 4 12B is the smaller, faster fallback.

On this class of machine, Muse decode is only a few tokens per second. During an OpenCode session on a 32 GB Apple Silicon Mac, Muse generated about 6 to 7 tokens per second. OpenCode spends a full model turn on each read, write, edit, and check, so a large "build the whole thing" request takes many minutes.

Work in small pieces:

1. Start the model from the OUTPOST project directory:

```bash
cd /Volumes/OUTPOST1/OUTPOST/project
python3 outpost.py serve muse
```

2. In a second terminal, change to the project you want to edit, then launch OpenCode with the full path to `outpost.py`. OpenCode uses the current working directory as its workspace. Starting it from `OUTPOST/project` makes the coding agent follow OUTPOST's own repository instructions.

```bash
cd /path/to/your/project
python3 /Volumes/OUTPOST1/OUTPOST/project/outpost.py code
```

3. Ask for one concrete change at a time, such as creating one file, fixing one bug, or adding one control. Keep each write small enough to finish in a single turn. OpenCode currently allows 4096 output tokens per reply, so a large single-file write can be cut off.

4. For a one-file answer that does not need tools, `python3 outpost.py chat muse` is faster than OpenCode.

The 32768-token default is large enough for OpenCode's own prompt and tools. An 8192-token window fills quickly, file writes get cut off, and compaction can fail. If you override `--ctx`, restart `serve` and start a new OpenCode session.
