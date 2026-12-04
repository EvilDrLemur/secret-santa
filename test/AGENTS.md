# Tests and snapshots

Run `uv run --locked python -m pytest` from the repository root. [conftest.py](conftest.py) supplies fictional people and households, including a household with delivery notes and a child with a CC address.

[test_delivery.py](test_delivery.py) exercises an SMTP disconnect after one confirmed send. The retry must use the original draw, skip the confirmed giver, hold the uncertain giver, and send the pending assignment. Use a temporary working directory for the input JSON and the resulting saved draw. Set test-specific CC addresses before writing the roster.

[test_saved_draw.py](test_saved_draw.py) exercises the root and module launchers in separate processes, using saved contacts after the JSON changes or disappears, and resolving uncertain deliveries offline. Keep the pre-ID SQLite fixture independent of the current JSON writer. Verify the installed launcher with the [wheel smoke check](../README.md#verify-the-built-wheel).

[test_matchmaker.py](santa_common/test_matchmaker.py) checks the 2–2–4 split in grouped and interleaved roster order, and the error for an impossible 5–3 split. Assert giver order, one gift per receiver, and household exclusions across draws.

[test_email.py](santa_common/test_email.py) passes a giver and a receiver with delivery notes to `make_email_content`. Its single Syrupy assertion compares the entire `plain` and `html` strings, including whitespace, with [test_email.ambr](santa_common/__snapshots__/test_email.ambr).

## Updating email copy

Run the test normally to see the difference. When the copy change is intentional, regenerate the snapshot, inspect both message bodies in the diff, then rerun without the update flag.

```sh
uv run --locked python -m pytest test/santa_common/test_email.py --snapshot-update
git diff -- test/santa_common/__snapshots__/test_email.ambr
uv run --locked python -m pytest
```

The snapshot covers message bodies only. For changes to MIME headers, pairing, or CLI delivery, exercise those paths directly with fictional participants. In delivery tests, replace `secret_santa.delivery.getpass.getpass` and `secret_santa.delivery.smtplib.SMTP_SSL` with test doubles so tests run unattended and offline.
