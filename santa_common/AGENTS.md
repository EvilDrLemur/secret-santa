# Roster, matching, and email

## Roster

[houses.py](houses.py) defines `Household(address_1, address_2, notes=None)`. [people.py](people.py) defines `Person(first, last, email, household, cc=None)` and the `EVERYONE` tuple used to create a new draw. Saved draws use their own roster snapshot. To populate a local roster, create household objects, reuse the same object for housemates, and put each participant in `EVERYONE` once. Keep real contact and address details out of commits.

Household equality compares hashes derived from both address lines **and the delivery notes**. Two records with the same address and different notes can be treated as separate households during matching.

## Matching

[matchmaker.py](matchmaker.py) returns a list of `(giver, receiver)` pairs in giver input order. Each giver draws from the remaining receivers outside their household. Removing each chosen receiver ensures a participant receives once for a roster of distinct people.

If a giver has no eligible receiver left, `make_pairs` starts the whole draw again. After `MAX_TRIES` (currently 10) unsuccessful attempts it raises `ValueError`. Even a feasible roster can exhaust the retries. For tests, assert assignment properties or control the choices when exercising retry behavior.

## Saved draws

[draw.py](draw.py) stores participant snapshots, pairs, and delivery status in SQLite. Keep the draw locked from loading the assignments through the last status update. Commit the uncertain status before calling SMTP and commit confirmation as soon as SMTP accepts the message.

## Email

[email.py](email.py) builds the message in two stages. `make_email_content` returns `plain` and `html` strings, both of which include the receiver’s delivery notes when present. For changes to the gift instructions, edit both versions and follow the [snapshot update instructions](../test/AGENTS.md). `make_mime_message` sets the headers and attaches the plain part first and HTML second as `multipart/alternative`.

Trace recipient changes through [the CLI](../secret_santa.py) as well. The giver’s optional `cc` addresses appear in the printed table and the MIME header. The SMTP call currently passes only `giver.email` as the envelope recipient, so those copies are not delivered.
