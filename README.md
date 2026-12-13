# ragidx-cli

Keyword index over a folder of local notes. `ragidx build` walks the notes
directory, stores token counts in SQLite, and `ragidx query` ranks notes by a
small tf-idf score.

```sh
python -m ragidx build notes/ --db idx.db
python -m ragidx query cron schedule -k 3 --db idx.db
```

Each hit prints title, score, path, and a body snippet. Pass `--json` for
machine-readable results. Tests run with
`python -m unittest discover -s tests`.
