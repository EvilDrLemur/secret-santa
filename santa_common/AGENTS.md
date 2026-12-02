# Roster, matching, and email

## Roster

[houses.py](houses.py) defines `Household(address_1, address_2, notes=None)`. [people.py](people.py) defines `Person(first, last, email, household, cc=None)` and the `EVERYONE` tuple used to create a new draw. Saved draws use their own roster snapshot. To populate a local roster, create household objects, reuse the same object for housemates, and put each participant in `EVERYONE` once. Keep real contact and address details out of commits.

Household equality compares hashes derived from both address lines **and the delivery notes**. Two records with the same address and different notes can be treated as separate households during matching.

## Matching

[matchmaker.py](matchmaker.py) returns `(giver, receiver)` pairs in giver input order. A nonempty roster is feasible exactly when the largest household has at least as many people outside it as inside. An oversized household raises `ValueError` with both counts and a suggested roster change.

Givers and receivers are grouped in the same shuffled household order. Each side shuffles the people within its groups independently. Rotating the receiver list by at least the largest household size in both circular directions puts every giver opposite a different household and uses every receiver once.

## Saved draws

[draw.py](draw.py) stores participant snapshots, pairs, and delivery status in SQLite. Keep the draw locked from loading the assignments through the last status update. Commit the uncertain status before calling SMTP and commit confirmation as soon as SMTP accepts the message.

## Email

[email.py](email.py) builds the message in two stages. `make_email_content` returns `plain` and `html` strings, both of which include the receiver’s delivery notes when present. For changes to the gift instructions, edit both versions and follow the [snapshot update instructions](../test/AGENTS.md). `make_mime_message` sets the headers and attaches the plain part first and HTML second as `multipart/alternative`.

Trace recipient changes through [the CLI](../secret_santa.py) as well. The giver’s optional `cc` addresses appear in the printed table and the MIME header. The SMTP call currently passes only `giver.email` as the envelope recipient, so those copies are not delivered.
