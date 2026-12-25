# Troubleshooting

## Drive not found

`doctor` lists mounted volumes. OUTPOST never creates `/Volumes/OUTPOST_A` or any other missing mount point. Attach the USB drive and wait for the operating system to mount it.

The current development machine has `/Volumes/OUTPOST1` and `/Volumes/OUTPOST2`, not `OUTPOST_A` and `OUTPOST_B`.

## Not enough RAM

Muse 30B and Qwen 27B need a machine with about 32 GB RAM. This Intel iMac has 8 GB and cannot run those models. Use the Apple Silicon Mac for inference tests.

## Intel Mac inference

Current official llama.cpp releases do not include a macOS Intel binary. OUTPOST stores the last official Intel build. The llama.cpp source archive is optional and is downloaded only with `provision --include-optional`. Muse Glimmer 1.5 vision support landed after that Intel binary was published, so Intel vision support must be confirmed by an actual run or a local rebuild.

## Python TLS errors

The python.org macOS installer may lack CA certificates. OUTPOST falls back to `/etc/ssl/cert.pem`. Portable Python builds used on the drives include their own certificates.

## llama-server will not start

Confirm the model file is present, only one server is using port 8080, and the extracted llama.cpp binary matches this CPU architecture.
