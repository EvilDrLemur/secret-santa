# Implementation tasks

## 1. Identify and validate the roster for a new draw

- [x] 1.1 Start with two regressions. In `test/santa_common/test_matchmaker.py`, build separate household records with ID `elm` and different notes. A roster containing only those housemates must report two members and zero eligible recipients. In `test/test_saved_draw.py`, exercise both preview and send with repeated participant ID `p-17`. Require a nonzero result naming the ID, no saved assignment database, and no password prompt or SMTP connection. Confirm the current code fails these cases.
- [x] 1.2 Add the keyword-only ID fields and implement equality and hashing in `santa_common/houses.py` and `santa_common/people.py`. Verify that two records of the same kind with the same ID compare equal and hash alike after delivery details change, distinct IDs compare unequal, and legacy positional constructors still work.
- [x] 1.3 Validate IDs and reject duplicate participant IDs in `make_pairs` before randomization. Group indices by household ID and keep the existing block rotation and giver order. Update the matching and CLI test rosters that create draws with explicit IDs. Pass the regressions from 1.1, the existing 2–2–4 and 5–3 cases, and focused cases for missing, blank, whitespace-padded, or non-string IDs.
- [x] 1.4 Exercise the shared-inbox case through a new CLI preview with two households of two. Verify four separate giver assignments, each participant appearing once on each side, and two named giver rows showing the shared email. Count people independently of email.
- [x] 1.5 Update the roster instructions in `README.md` and `santa_common/AGENTS.md`. Use a fictional example with one ID per person and a common household ID for housemates. Verify the example creates a valid preview in a temporary working directory.

## 2. Read both generations of saved draws

- [x] 2.1 In `test/test_saved_draw.py`, seed the original SQLite layout directly with fictional pre-ID JSON and three assignments. With an empty current roster, verify preview shows the original pairs, numbers, and statuses. Resume with mocked SMTP and confirm that only pending assignment 3 is sent to its saved contacts for its saved recipient. Verify assignment 1 stays confirmed, assignment 2 stays uncertain until offline confirmation by number, and assignment 3 becomes confirmed.
- [x] 2.2 Extend `_pack` and `_unpack` in `santa_common/draw.py` for the two ID fields. Round-trip a new draw and assert each giver’s and receiver’s participant and household IDs. Exercise malformed and partially present IDs through the saved-draw error path, then rerun the pre-ID fixture and the existing restart, retry, and interrupted-send tests.
- [x] 2.3 Update the README recovery section with the upgrade and rollback behavior. Check that the instructions distinguish roster IDs from the numeric assignment number accepted by `--confirm` and `--retry`, and explain which CLI version can finish a new-format draw.

## 3. Verify the integrated CLI

- [x] 3.1 Run `poetry run python -m pytest`, `poetry run python secret_santa.py --help`, and `pre-commit run --all-files`. Verify the email snapshot and existing delivery checks pass alongside the four roster cases, using mocked SMTP for every send.
