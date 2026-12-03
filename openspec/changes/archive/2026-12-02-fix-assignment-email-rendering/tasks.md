# Implementation tasks

## 1. Render and verify both assignment email bodies

- [x] 1.1 In `test/santa_common/test_email.py`, use a fictional assignment with punctuation in all seven HTML roster fields. Reuse it for the existing two-body snapshot and focused checks. Run the focused checks against the current renderer to confirm both defects independently: the plain-text surname has a leading dollar sign, and the HTML contains raw roster markup.
- [x] 1.2 Correct the plain-text name line in `make_email_content`. Verify that the full name and two address lines appear consecutively with their original characters, the supplied note reads `Use <porch> & ring` verbatim, and both bodies retain the `$30` limit.
- [x] 1.3 Apply standard-library HTML escaping at each roster insertion in the HTML body. Check the greeting, both occurrences of the recipient’s first name, surname, displayed recipient email, both address lines, and note against literal expected HTML fragments. For the note, require `Use &lt;porch&gt; &amp; ring` inside the special-notes item.
- [x] 1.4 Exercise a household with `notes=None` in a separate test. Verify that the plain-text body ends at the holiday greeting after trimming trailing whitespace, and the ordinary HTML gift instructions are followed by the end of the list with no special-notes item.
- [x] 1.5 Regenerate the email snapshot with `poetry run python -m pytest test/santa_common/test_email.py --snapshot-update`. Inspect both bodies in `git diff -- test/santa_common/__snapshots__/test_email.ambr`, then rerun the same test file without the update flag. Verify the mailing label, intentional punctuation, and surrounding gift instructions in the diff.

## 2. Run repository checks

- [x] 2.1 Run `poetry run python -m pytest` and `pre-commit run --all-files`. Verify the email snapshot passes alongside the existing saved-draw and mocked-delivery tests.
