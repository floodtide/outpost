# Troubleshooting

## Drive not found

`doctor` lists mounted volumes. OUTPOST never creates `/Volumes/OUTPOST_A` or any other missing mount point. Attach the USB drive and wait for the operating system to mount it.

The current development machine has `/Volumes/OUTPOST1` and `/Volumes/OUTPOST2`, not `OUTPOST_A` and `OUTPOST_B`.

## Not enough RAM

Muse 30B and Qwen 27B need a machine with about 32 GB RAM. This Intel iMac has 8 GB and cannot run those models. Use the Apple Silicon Mac for inference tests.

On a 32 GB Apple Silicon Mac, load only one of those models at a time. Starting `chat` while `serve` is already running, or starting a second model, produces:

```text
ggml_metal_synchronize: error: command buffer 0 failed with status 5
Insufficient Memory (kIOGPUCommandBufferCallbackErrorOutOfMemory)
Compute error.
```

Stop the existing llama.cpp process, then launch the model you want. After a Metal out-of-memory failure, restart the server before sending another prompt.

## Intel Mac inference

Current official llama.cpp releases do not include a macOS Intel binary. OUTPOST stores the last official Intel build. The llama.cpp source archive is optional and is downloaded only with `provision --include-optional`. Muse Glimmer 1.5 vision support landed after that Intel binary was published, so Intel vision support must be confirmed by an actual run or a local rebuild.

## Python TLS errors

The python.org macOS installer may lack CA certificates. OUTPOST falls back to `/etc/ssl/cert.pem`. Portable Python builds used on the drives include their own certificates.

## llama-server will not start

Confirm the model file is present, only one llama.cpp process is running, port 8080 is free, and the extracted llama.cpp binary matches this CPU architecture. Run `python3 outpost.py extract` if the binary is missing.

## OpenCode will not start

Run `python3 outpost.py extract`, start the matching model with `python3 outpost.py serve muse` or another model ID, then run `python3 outpost.py code`. If the model is not being served, `code` exits and prints the matching `serve` command. See [CLI](CLI.md).
