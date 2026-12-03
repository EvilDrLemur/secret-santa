# Tasks

## 1. Read the roster file

- [x] 1.1 Convert `Person` and `Household` to dataclasses. Run `test/santa_common/test_identity.py` to verify constructor compatibility, read-only IDs, editable details, and equality and hashing with and without IDs. Verify the existing email snapshot still passes with the same display strings.
- [x] 1.2 Implement `load_roster(path)` in `santa_common/roster.py` using `json.load` and the two dataclasses. Test file order, stable IDs, shared inboxes, distinct delivery details for the same household ID, and omitted, null, and supplied CC lists and notes.
- [x] 1.3 Validate the root object, participant array, nested household, required string fields, and optional field types. Test missing and unreadable files, malformed JSON with line and column, missing fields, and a string at `participants[1].cc`. Assert each error gives the selected path and identifies the cause.

## 2. Use JSON for new draws

- [x] 2.1 Add `--roster PATH` and a keyword-only roster path on `main`. Replace the `EVERYONE` input with a load and match inside the locked new-draw branch. Exercise the argument parser with distinct default and override files, assert the saved giver order, and cover a first send with mocked password and SMTP.
- [x] 2.2 Include the selected path in matcher errors. Exercise a bad CC value, duplicate participant ID, and infeasible household on a first send. Verify a nonzero result, an actionable diagnostic, no named assignment database, and zero password or SMTP calls. Fix the input and preview successfully under the same draw name.
- [x] 2.3 Migrate the delivery and saved-draw fixtures to temporary JSON files, including the subprocess preview. Write each test's custom CC values before the draw is created. Run `poetry run python -m pytest test/test_delivery.py test/test_saved_draw.py` and retain the checks for a single match operation, CC envelopes, and interrupted delivery.

## 3. Reopen saved draws independently of the file

- [x] 3.1 Add a regression that edits names and contacts after preview. Reopen the same draw and verify its original assignment numbers, pairs, contact details, and statuses. Keep the independently seeded pre-ID SQLite fixture passing with no roster file.
- [x] 3.2 Remove the source after an interrupted send and pass a missing `--roster` path on resume. Verify only pending rows reach mocked SMTP using saved contacts. Exercise both offline decisions on uncertain rows by original number and assert the resulting statuses with no password or SMTP calls.

## 4. Ship and verify the fictional dry draw

- [x] 4.1 Add the proposal's four participants to `examples/roster.json` and ignore the root `/roster.json`. Verify with `git check-ignore --no-index` that the private root file and draw database are ignored and the example can be tracked. Update the README and repository guidance to explain the fields, Python roster migration, working directory, and when a saved draw takes precedence.
- [x] 4.2 Document and run `poetry run python secret_santa.py --roster examples/roster.json --draw example --sender-email organizer@example.invalid` twice from the root of an isolated project copy with no private roster or saved draws. Verify four pending rows in file order, one cross-household recipient per giver, every recipient used once, and the same numbers and pairs on the second preview. Check the saved individual notes and CC, and verify preview skips the password prompt and SMTP.
- [x] 4.3 Run `poetry run python -m pytest`, `poetry run python secret_santa.py --help`, and `pre-commit run --all-files`. Verify the suite and repository checks pass and the CLI help lists `--roster PATH`.
