# Knowledge library

The selected English Wikipedia edition is the Kiwix `nopic` ZIM: full article text without most images.

That file is about 49 GiB. It can fit on a 123 GB drive with the three models, but it leaves little room for later Wikipedia updates. Alternatives are listed by `python3 outpost.py plan`.

Additional references include WikiMed, physics, mathematics, computing, Wikibooks, Appropedia, water notes, survival notes, Python documentation, SQLite documentation, and the Node.js source documentation.

Open Wikipedia with:

```bash
python3 outpost.py wiki
python3 outpost.py index
```

Authoritative manuals and government or university publications should be preferred over AI-generated guidance. Version one does not include a vector database or RAG pipeline.
