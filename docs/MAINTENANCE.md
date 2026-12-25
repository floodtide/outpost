# Maintenance

Run this about once a month:

```bash
python3 outpost.py maintenance
python3 outpost.py doctor
python3 outpost.py status
python3 outpost.py verify
python3 outpost.py test
python3 outpost.py update --check
```

The command inspects both drives, verifies checksums, runs the lightweight test suite, reports pinned versions, and writes a dated report.

Offline verification does not need internet access. Update checks report newer upstream versions when the network is available. Models are not replaced automatically.

Keep at least 10 GiB free on each drive. Do not delete a working model or ZIM to make room for a replacement until the new file is downloaded and verified.
