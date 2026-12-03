# assignment-email Specification

## Purpose

Givers use the assignment email to identify their recipient, copy a mailing label, and follow delivery instructions in either the plain-text or HTML version.

## Requirements

### Requirement: Copyable plain-text mailing label

The plain-text body SHALL print the recipient’s first name, one space, and last name on a single line. It SHALL print the two household address lines directly below the name in roster order, preserving the roster text verbatim.

#### Scenario: Copy a recipient’s name and address from the plain-text body

- **GIVEN** the recipient is `Blair O'Neil` and the address lines are `14 Elm & Oak Lane` and `Unit <4>, Example Town`
- **WHEN** the giver reads the plain-text mailing label
- **THEN** its three consecutive lines read `Blair O'Neil`, `14 Elm & Oak Lane`, and `Unit <4>, Example Town`
- **AND** the gift instructions in both email bodies still show the `$30` limit

### Requirement: HTML displays roster values as literal text

The HTML body SHALL escape roster values exactly once at every occurrence so the displayed characters match the roster. This applies to the giver’s first name, the recipient’s first name, surname and displayed email address, both address lines, and any delivery note.

#### Scenario: Names, contact details, and address lines contain punctuation

- **GIVEN** the giver’s first name is `Jo & Sam` and the recipient’s first and last names are `Blair <Bee>` and `O'Neil`
- **AND** the recipient’s email is `blair&bee@example.invalid` and the address lines are `14 Elm & Oak Lane` and `Unit "West" <4>`
- **WHEN** the giver reads the rendered HTML email
- **THEN** the greeting shows `Jo & Sam`, and the assignment sentence shows `Blair <Bee>` and `blair&bee@example.invalid`
- **AND** the mailing label shows `Blair <Bee> O'Neil`, followed by both address lines with their original punctuation

### Requirement: Optional delivery notes

Both email bodies SHALL include the recipient household’s delivery note when supplied. When the household has no note, both bodies SHALL omit the note and the HTML body SHALL omit the special-notes list item.

#### Scenario: A note contains angle brackets and an ampersand

- **GIVEN** the recipient’s delivery note is `Use <porch> & ring`
- **WHEN** the assignment email is prepared
- **THEN** the plain-text body contains `Use <porch> & ring`
- **AND** the HTML source contains `Use &lt;porch&gt; &amp; ring` and displays `Use <porch> & ring` to the reader

#### Scenario: The household has no delivery note

- **GIVEN** the recipient’s household has no delivery note
- **WHEN** the assignment email is prepared
- **THEN** the plain-text body ends after the holiday greeting
- **AND** the HTML body omits the special-notes label and its list item
