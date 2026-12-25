# Recovery

## One damaged drive

1. Attach both drives.
2. Run `python3 outpost.py verify`.
3. Run `python3 outpost.py sync`.

`sync` copies a file only when the source copy matches the recorded size and hash. It does not copy deletions or damaged files onto the healthy drive.

## One remaining drive

The remaining drive is a complete environment. Use it directly. To rebuild the second drive, attach a blank or damaged OUTPOST volume that is already formatted exFAT and mounted, then run `sync` or `provision`.

Do not format a drive from these tools.

## Reconstruct from this repository

If both drives are lost but this Git repository remains, attach two empty exFAT USB drives named so they mount as OUTPOST volumes, review `python3 outpost.py plan`, then run `python3 outpost.py provision --yes`.
