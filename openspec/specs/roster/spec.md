# roster Specification

## Purpose

The roster identifies each participant and household so a draw can enforce household exclusions, distinguish people who share contact details, and honor previously saved assignments.

## Requirements

### Requirement: Household ID determines eligibility

Each household SHALL have a stable ID. Participants who share a household ID SHALL be ineligible to draw each other regardless of their delivery notes.

#### Scenario: Different delivery notes in the only household

- **GIVEN** the roster contains only Avery and Blair, both with household ID `elm`
- **AND** Avery’s notes say “Use porch” and Blair’s say “Ring bell”
- **WHEN** the organizer requests a new draw
- **THEN** the CLI rejects the draw because neither participant has an eligible recipient outside the household

### Requirement: Participant IDs are unique within a new draw

Each participant SHALL have a stable ID independent of name and contact details. Before drawing names, the CLI SHALL reject a new roster containing a repeated participant ID and identify that ID in the error.

#### Scenario: Two entries repeat an ID despite different contact details

- **GIVEN** two roster entries in different households have different names and emails but both use participant ID `p-17`
- **WHEN** the organizer previews or sends a new named draw
- **THEN** the CLI reports the duplicate ID `p-17`
- **AND** it creates no assignments and sends no email

### Requirement: Distinct participants can share an email

The draw SHALL accept a shared contact email for distinct participant IDs. In a feasible draw, each participant SHALL appear once as a giver and once as a recipient.

#### Scenario: Two givers share an inbox

- **GIVEN** Avery and Blair have distinct participant IDs, share a household and contact email, and two other participants belong to a second household
- **WHEN** the organizer previews a new draw
- **THEN** all four participants appear once as givers and once as recipients
- **AND** Avery’s and Blair’s separate giver assignments both list the shared contact email

### Requirement: Draws saved before roster IDs remain usable

For a draw saved before participant and household IDs existed, the CLI SHALL use the saved roster, pairs, assignment numbers, and delivery statuses for preview, resumed delivery, and offline review, independently of the current roster.

#### Scenario: Resume an interrupted draw created before IDs existed

- **GIVEN** a saved draw contains no roster IDs and the current roster is empty
- **AND** assignment 1 is confirmed, assignment 2 is uncertain, and assignment 3 is pending
- **WHEN** the organizer previews that draw
- **THEN** the CLI shows the original pairs, assignment numbers, and statuses
- **WHEN** the organizer approves the pending batch on a resumed send and the mail server accepts assignment 3
- **THEN** the CLI sends only assignment 3 using its saved contact details and recipient, and records it as confirmed
- **AND** assignment 1 stays confirmed and assignment 2 stays uncertain
- **WHEN** the organizer uses offline review to confirm assignment 2 by its original number
- **THEN** the CLI records assignment 2 as confirmed without sending another email

### Requirement: Select a local roster for a new draw

On the first preview or send for a draw name, the CLI SHALL load the roster from `roster.json` in the working directory or from the path supplied with `--roster PATH`. Relative paths SHALL resolve from the working directory.

#### Scenario: Start an exchange with the default private roster

- **GIVEN** the working directory contains a valid `roster.json` and the named draw is new
- **WHEN** the organizer previews that draw without supplying `--roster`
- **THEN** the CLI creates the draw from the participants in that file

#### Scenario: Select a different roster

- **GIVEN** the default roster and `exchanges/winter.json` contain different participants
- **WHEN** the organizer starts a new draw with `--roster exchanges/winter.json`
- **THEN** the CLI draws from the participants in `exchanges/winter.json`

### Requirement: JSON participant and household fields

The roster SHALL be a JSON object with an ordered `participants` array. Each participant SHALL have string fields `participant_id`, `first`, `last`, and `email`, and a `household` object with string fields `household_id`, `address_1`, and `address_2`. Two empty address lines indicate that no mailing address was supplied. A participant’s optional `cc` is an array of email strings. A participant’s optional `excluded_recipient_ids` is an array of existing participant IDs that this giver SHALL NOT draw. This restriction applies only to that giver. A household’s optional `notes` is a string. Optional fields MAY be omitted or set to `null`.

#### Scenario: Housemates share an inbox and retain individual delivery details

- **GIVEN** the roster lists Avery and Blair with distinct participant IDs, the same household ID and email, and different delivery notes
- **AND** the two other participants are in a second household, and one has a CC address
- **WHEN** the CLI previews a new draw
- **THEN** it lists all four givers in file order, pairs each with someone from the other household, and uses each recipient once
- **AND** the saved roster preserves each person’s delivery note and the configured giver’s CC address

### Requirement: Report unusable roster input before creating assignments

For a new draw the CLI SHALL exit with an actionable error if the selected file is missing or unreadable, contains malformed JSON, or fails roster validation. It SHALL report the path and enough detail to locate the problem before saving assignments, requesting an email password, or contacting SMTP.

#### Scenario: The selected file cannot be read or parsed

- **WHEN** the organizer previews a new draw using a missing file or a file with malformed JSON
- **THEN** the CLI reports which path failed and why, exits unsuccessfully, and creates no assignments

#### Scenario: A participant field has the wrong type

- **GIVEN** the second participant has a single string for `cc`
- **WHEN** the organizer starts a new draw with email delivery enabled
- **THEN** the error identifies the participant entry and explains that `cc` expects a list of email strings
- **AND** the CLI exits before saving assignments, prompting for a password, or contacting SMTP

### Requirement: Preview a fictional roster without editing Python

The repository SHALL ship `examples/roster.json` with four fictional participants in two households and document how to preview it. Git SHALL ignore every other file named `roster.json` in the checkout and the saved draw directory.

#### Scenario: Run the documented dry draw twice

- **GIVEN** a fresh checkout with no private roster and no draw named `example`
- **WHEN** the organizer runs `uv run --locked python secret_santa.py --roster examples/roster.json --draw example --sender-email organizer@example.invalid` from the repository root
- **THEN** the CLI saves and prints four pending cross-household assignments without a password prompt or SMTP connection
- **WHEN** the organizer repeats the command from the same directory
- **THEN** the CLI prints the same assignment numbers, pairs, and pending statuses

### Requirement: Use saved assignments independently of the input file

Once a named draw exists, the CLI SHALL use its saved roster, assignments, numbers, and delivery progress for preview, send, and offline review. Those operations SHALL work without opening or validating the default or explicitly supplied roster file.

#### Scenario: Preview after the organizer edits the file

- **GIVEN** an organizer has saved a draw and then changed participant names or contacts in its JSON file
- **WHEN** the organizer previews the same draw again
- **THEN** the table shows the original names, contacts, assignment numbers, pairs, and current delivery statuses

#### Scenario: Resume delivery and review after the source disappears

- **GIVEN** a draw has confirmed, uncertain, and pending assignments and its JSON file has been removed
- **WHEN** the organizer resumes the named draw with `--send-emails` and approves its pending batch, even with `--roster` pointing to the missing file
- **THEN** the CLI attempts only pending assignments using their saved recipients and contact details
- **WHEN** the organizer uses `--confirm` or `--retry` on an uncertain assignment’s original number
- **THEN** offline review records the decision in the saved draw without requiring the roster file or sending email

### Requirement: Confirm a pending batch before delivery

On each `--send-emails` run, the CLI SHALL show all saved assignments and delivery addresses. If any assignments are pending, it SHALL prompt for approval of the displayed batch before requesting the sender’s password or connecting to SMTP. Only `y` or `yes`, case-insensitive, SHALL authorize delivery.

#### Scenario: Decline the first send and reopen the draw

- **WHEN** the organizer uses `--send-emails` on a new draw and presses Enter or chooses `n`
- **THEN** the CLI stops before requesting a password or connecting to SMTP
- **AND** reopening the named draw shows the same assignments, all still pending

#### Scenario: Reroll before sending

- **GIVEN** a rerollable saved draw is open for review
- **WHEN** the organizer enters `r` or `reroll`
- **THEN** the CLI saves a different valid pairing if one exists and shows it before prompting again
- **AND** if only the displayed draw is possible, the CLI explains this and offers send or exit
- **AND** rerolling uses the saved roster and contacts, including each giver’s exclusions
- **AND** after the first delivery attempt, the CLI preserves the pairings even if all deliveries later return to pending
