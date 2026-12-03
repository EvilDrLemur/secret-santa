# Load a local JSON roster

## Why

Starting an exchange currently requires editing the Python `EVERYONE` tuple with private contact and delivery details. A local JSON file lets the organizer prepare a roster separately and try the same workflow with a fictional example.

## What Changes

- **BREAKING for new draws.** The first preview or send reads `roster.json` from the working directory by default. `--roster PATH` selects a different file. Organizers with a Python roster move its entries into JSON before starting their next exchange.
- The file is an object with an ordered `participants` array. Each entry has `participant_id`, `first`, `last`, `email`, and a nested `household` with `household_id`, `address_1`, and `address_2`. Those ID, name, email, and address fields are strings. Optional `cc` is an array of email strings on the participant. Optional `notes` is a string on the household. Omission or JSON `null` means no copies or no note, respectively.
- Report a missing file, malformed JSON, or invalid roster before saving assignments or starting delivery. Document the format in the README, ignore the private root `/roster.json` and saved `.secret-santa/` directory in Git, and ship `examples/roster.json` with fictional data.
- Open a saved draw by name before consulting the roster path. Later previews, sends, and offline reviews use its saved pairs, contact details, assignment numbers, and progress even if the JSON has changed or disappeared.

### Example dry draw

The proposed `examples/roster.json` has four people in two households. Avery and Blair share an inbox and a household ID while keeping separate delivery notes. Cam has one CC.

```json
{
  "participants": [
    {
      "participant_id": "avery", "first": "Avery", "last": "Reed", "email": "reed@example.invalid",
      "household": {"household_id": "elm", "address_1": "10 Elm Lane", "address_2": "Example Town", "notes": "Use porch"}
    },
    {
      "participant_id": "blair", "first": "Blair", "last": "Reed", "email": "reed@example.invalid",
      "household": {"household_id": "elm", "address_1": "10 Elm Lane", "address_2": "Example Town", "notes": "Ring bell"}
    },
    {
      "participant_id": "cam", "first": "Cam", "last": "Park", "email": "cam@example.invalid", "cc": ["helper@example.invalid"],
      "household": {"household_id": "pine", "address_1": "28 Pine Road", "address_2": "Example Town"}
    },
    {
      "participant_id": "drew", "first": "Drew", "last": "Park", "email": "drew@example.invalid",
      "household": {"household_id": "pine", "address_1": "28 Pine Road", "address_2": "Example Town"}
    }
  ]
}
```

Run the proposed preview from the repository root.

```sh
poetry run python secret_santa.py --roster examples/roster.json --draw example --sender-email organizer@example.invalid
```

The first preview saves four pending cross-household assignments and prints them without a password prompt or SMTP connection. Repeating the command in the same directory shows the same pairs.

## Capabilities

### New Capabilities

### Modified Capabilities

- `roster` gains a local input format, file selection for new draws, and explicit reuse of saved assignments independently of that file.

## Impact

The participant entries mirror the public fields of the existing Python `Person` and `Household` classes, which the saved-draw reader already constructs from JSON. The outer `participants` object is new. This change affects CLI input, roster validation, setup documentation, Git ignore rules, and tests for new and saved draws.
