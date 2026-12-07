# secret-santa

Draw one gift recipient per person from a local JSON roster. Each giver gets someone outside their household. Preview the assignments or email them to the participants.

## Setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run the following commands. The checkout selects Python 3.15 by default. uv downloads it if needed. The package supports Python 3.13 or later with the standard library `sqlite3` module.

```bash
git clone git@github.com:EvilDrLemur/secret-santa.git
cd secret-santa
uv sync --locked
uv run --locked python -m secret_santa --help
```

-----

## Usage

To use the checkout's installation from another directory, activate it with `source .venv/bin/activate` from the repository root. Then run the module launcher from the directory where you want to keep the exchange.

```sh
python -m secret_santa --help
```

From the checkout, `python secret_santa.py --help` uses the same arguments and draw state.

### Try a fictional draw

From the repository root, preview the four people in the [example roster](examples/roster.json).

```sh
uv run --locked python secret_santa.py --roster examples/roster.json --draw example --sender-email organizer@example.invalid
```

The first run prints and saves four pending assignments without asking for a password or sending email. Run the same command again to see the same assignment numbers, pairs, and statuses.

### Prepare your own roster

Copy the [fictional example](examples/roster.json) into your exchange directory as `roster.json`, then edit the copy. Git ignores files named `roster.json` throughout this checkout. The tracked example at `examples/roster.json` is the sole exception. For a differently named private file inside the checkout, keep it in the ignored `.secret-santa/` directory and pass its path, for example `--roster .secret-santa/winter.json`. Relative paths resolve from your working directory.

The file is a UTF-8 JSON object containing a `participants` array in the order you want givers to appear in the preview.

| Object | Required fields | Optional fields |
| --- | --- | --- |
| Each participant | Strings `participant_id`, `first`, `last`, and `email`, plus a `household` object | `cc` lists addresses to copy on this giver's email. `excluded_recipient_ids` lists participant IDs this giver cannot draw. |
| Each nested household | Strings `household_id`, `address_1`, and `address_2` | `notes`, a string with delivery instructions for this participant |

You can omit optional fields or set them to `null`. Give every participant a unique ID, even if they share an inbox. Use the same household ID for housemates, even if their delivery notes differ. IDs are nonempty, case-sensitive strings with no leading or trailing whitespace. At most half the participants can belong to any one household.

For a participant without a mailing address, use empty strings for both address lines. To exclude a particular recipient, put their ID in the giver's `excluded_recipient_ids` array. The reverse pairing is still eligible if they live in different households and the other giver allows it.

If your roster was defined in Python, copy its people into the JSON array in their original order before starting your next exchange. Retain their participant and household IDs, or assign IDs if the roster predates them.

Run the preview from the directory you will use for the exchange. Replace the example sender with your Gmail address.

```sh
python -m secret_santa --draw family-2026 --sender-email sender@example.invalid
```

The first preview or send saves the roster and assignments under `.secret-santa/` in the current directory. This Git-ignored directory contains private contact details and gift assignments. Keep it for the duration of the exchange. Later previews, sends, and offline reviews with the same draw name use the saved assignments, contacts, and delivery progress, even if you edit or remove the JSON file. Omitting `--draw` uses the name `default`. Choose a fresh draw name to use an updated roster.

### Preview emails offline

Use `--preview-emails` to export one message per saved assignment, or use `--preview-gift-ideas` to export the shared wish-list message. Both print the path to a new preview directory under `.secret-santa/`. Open `.html` in a browser, `.txt` for the plain-text body and headers, or `.eml` for the full message. The previews use the same subject, addresses, and message bodies as delivery. They require no password and leave delivery status intact. The files contain private exchange details.

```sh
python -m secret_santa --draw family-2026 --sender-email sender@example.invalid --preview-emails
python -m secret_santa --draw family-2026 --sender-email sender@example.invalid --preview-gift-ideas
```

### Set the season, gift limit, and subjects

Set these options on the first command that saves a new draw. The default subjects use the season year, which defaults to the current year. The gift limit defaults to $30 and appears in both emails. The subject options replace the full subject for their respective messages.

```sh
python -m secret_santa --draw family-custom-2026 --sender-email sender@example.invalid \
  --season 2026 --gift-limit 42.50 \
  --assignment-subject 'Your family gift exchange match' \
  --gift-ideas-subject 'Share your family gift ideas' \
  --preview-emails
```

Later commands use the saved settings. Choose a new draw name to start an exchange with different settings. Draws created by older versions save their email settings on the first email preview or send, or on a table preview that supplies these options.

### Send assignment emails

With `--send-emails`, the CLI first shows the saved assignments and delivery addresses. Review each giver, recipient, and CC, then choose at the terminal prompt:

- **Reroll** (`r` or `reroll`) saves and shows another valid set of assignments for the same roster. Repeat as often as you like. If there is only one valid draw, the CLI tells you.
- **Send** (`y` or `yes`) proceeds to the password prompt and sends the pending assignments on screen.
- **Save and exit** (`n` or Enter) keeps the last table for the next run. Answers are case-insensitive.

Rerolls are available before the first email delivery attempt. Once delivery starts, retries always use the same pairings. Older draws need saved roster IDs and an untouched, all-pending assignment database to offer a reroll.

Before asking for your password or connecting to SMTP, the CLI checks the sender and the addresses for the entire outgoing batch. Each sender, participant, and CC field accepts one mailbox, with an optional display name. Address checks run locally and validate syntax. The SMTP connection uses ASCII mailbox addresses, with Unicode supported in display names and message content.

```sh
python -m secret_santa --draw family-2026 --sender-email sender@example.invalid --send-emails
```

### Start the gift-ideas thread

Use the same draw name and working directory as the invitations. Substitute your Gmail address for the example sender.

```sh
python -m secret_santa --draw family-2026 --sender-email sender@example.invalid --send-gift-ideas
```

Review the recipients, subject, and message at the prompt. Press Enter to finish the preview or type `y` to send one group email. It asks everyone to use **Reply All** to share gifts they would like within the draw's gift limit. Participants appear in To and additional roster contacts in Cc, with each inbox listed once. The group message keeps the pairings private.

The draw records when the group email has been sent. If delivery is uncertain, check the sender's Sent folder and verify receipt. Use `--draw family-2026 --confirm gift-ideas` to record receipt, or `--draw family-2026 --retry gift-ideas` if the email never arrived. A retry goes to the full group the next time you approve `--send-gift-ideas`, including anyone who received the first attempt.

### Recovering an interrupted send

Rerun the same send command to deliver the remaining **pending** assignments. It skips **confirmed** entries and holds **uncertain** entries for review. An uncertain entry means the sender lacks a recorded SMTP confirmation and the email may already have arrived. A send exits with status 1 while any entries still need review, even when it has delivered all pending assignments.

Use the numeric assignment ID in the preview table to resolve an uncertain delivery. The roster IDs identify people and households. The number accepted by `--confirm` and `--retry` identifies one delivery within the named draw. Once you verify receipt for assignment 2, this command marks it confirmed.

```sh
python -m secret_santa --draw family-2026 --confirm 2
```

If you verify the email did not arrive, use `python -m secret_santa --draw family-2026 --retry 2` to queue it. Both review commands work offline. Queued messages go out when you approve the pending batch on a later `--send-emails` run.

If SMTP accepts some recipients and refuses others, the send reports the refused addresses and holds the assignment for review. Requeuing sends to the entire original recipient list, including addresses that already accepted the message.

After upgrading, you can preview, resume, or review a draw saved before roster IDs existed. Use the original directory and draw name to keep its assignments and delivery progress. If you roll back the CLI, use a version that supports roster IDs to finish any draw created after the upgrade.

## Verify the built wheel

From the repository root, build the wheel, install it in a fresh virtual environment, and check the installed CLI from a temporary directory. Its help should list `--roster`, `--draw`, `--preview-emails`, `--preview-gift-ideas`, `--send-emails`, `--confirm`, and `--retry`.

```sh
(
  set -eu
  smoke_dir=$(mktemp -d)
  uv build --wheel --out-dir "$smoke_dir/dist"
  uv venv "$smoke_dir/.venv"
  cd "$smoke_dir"
  uv pip install --python .venv/bin/python dist/*.whl
  .venv/bin/python -I -m secret_santa --help
)
```

-----
-----

## Points of Improvement

* Only works with gmail (could add SMTP param)
* Have to handcraft JSON files with people + addresses. Yuck. (read from gDrive? gContacts?)
* Better to template email text/HTML instead of what I'm doing (jinja?)
* Tests
* Rules for assigning are hardcoded. For example if only one house wants to play it won't work.
