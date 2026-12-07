# Secret Santa package

## Entry points

Both `python secret_santa.py` from the checkout and `python -m secret_santa` use the parser in `cli.py`. Keep argument handling, the printed assignment table, and named-draw orchestration there. A relative roster path and the saved draw directory belong to the caller's working directory. [CLI](cli.py) · [Module launcher](__main__.py) · [Root launcher](../secret_santa.py)

## Roster

[roster.py](roster.py) reads a UTF-8 JSON object with a `participants` array. It constructs a [Person](people.py) dataclass with a nested [Household](houses.py) dataclass for each entry, in file order. The participant's `cc` and the household's `notes` can each be omitted or null. See the [fictional two-household roster](../examples/roster.json) for the full format.

Supply both IDs for new draws as nonempty, case-sensitive strings without leading or trailing whitespace. Each participant needs a unique ID, including people who share an email address. Housemates share one household ID and each entry retains its own delivery details. Keep real contact and address details out of commits.

## Matching

[matchmaker.py](matchmaker.py) returns `(giver, receiver)` pairs in giver input order. With household exclusions alone, a nonempty roster is feasible exactly when the largest household has at least as many people outside it as inside. An oversized household raises `ValueError` with both counts and a suggested roster change.

For household-only draws, givers and receivers are grouped in the same shuffled household order. Each side shuffles the people within its groups independently. Rotating the receiver list by at least the largest household size in both circular directions puts every giver opposite a different household and uses every receiver once. When a giver has `excluded_recipient_ids`, the matcher finds a complete pairing using only eligible recipients or reports that the exclusions make the draw impossible.

## Saved draws

[draw.py](draw.py) stores participant snapshots, pairs, email settings, and delivery status in SQLite. Read the JSON roster only when creating a draw. For a saved draw, use its snapshots and [email settings](settings.py) even when the source file is missing or the CLI supplies a different roster path. Load pre-ID snapshots with their original pairs and assignment numbers. New snapshots include both roster IDs. Keep the draw locked from loading the assignments through the last status update. Commit the uncertain status before calling SMTP and commit confirmation as soon as SMTP accepts the message.

## Email

[assignment_email.py](assignment_email.py) builds the assignment message in two stages. `make_email_content` returns `plain` and `html` strings, both of which include the receiver’s delivery notes when present. For changes to the gift instructions, edit both versions and follow the [snapshot update instructions](../test/AGENTS.md). `make_mime_message` and [the group email builder](gift_ideas.py) produce a standard-library `EmailMessage` with plain text first and HTML second as `multipart/alternative`. Use these builders for delivery and for [offline exports](email_preview.py).

## Delivery

`delivery.py` prepares the full outgoing batch before it prompts for credentials or opens the Gmail SMTP connection. [Mailbox parsing](mail.py) uses Python's email package. The giver’s address goes in `To` and their configured copies go in `Cc`. The SMTP envelope comes from the validated message headers. A partial SMTP refusal leaves the assignment uncertain for review. [SMTP delivery](delivery.py)
