# Fix assignment email rendering

## Why

The plain-text mailing label currently prints `Parent $Person`, which gives the giver an incorrect name to copy onto a package. In the HTML body, angle brackets in a delivery note such as `Use <porch> & ring` can hide part of the instruction.

## What Changes

- Print the recipient’s first and last names on one plain-text line, followed by the two address lines in roster order. Keep the `$30` gift limit in the message.
- Escape roster text once wherever it appears in the HTML body. This covers the giver’s first name, both appearances of the recipient’s first name, the surname, displayed recipient email, both address lines, and optional notes. Plain text uses the original characters.
- Show a supplied note in both bodies. With no note, omit the note text and the HTML special-notes item.

## Capabilities

### New Capabilities

- `assignment-email` describes how givers see recipient names, mailing addresses, and delivery notes in the two email formats.

### Modified Capabilities

## Impact

The change affects body rendering in `santa_common/email.py`. Use fictional names, contact details, addresses, and notes containing punctuation in `test/santa_common/test_email.py`. Review the plain-text and HTML bodies together in the updated email snapshot, and exercise the absent-note case separately.
