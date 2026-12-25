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

Only one model is loaded at a time. Stop `chat` or `serve` before starting another model. Context size defaults to 8192 tokens on a 32 GB machine, 4096 on 16 GB, and 2048 on 8 GB. Override with `--ctx` and `--ngl`.

The DFlash speculative decoding file for Muse is intentionally omitted from version one.
