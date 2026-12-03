# Roster

## Purpose

The roster identifies each participant and household so a draw can enforce household exclusions, distinguish people who share contact details, and honor previously saved assignments.

## ADDED Requirements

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
- **WHEN** the organizer resumes delivery and the mail server accepts assignment 3
- **THEN** the CLI sends only assignment 3 using its saved contact details and recipient, and records it as confirmed
- **AND** assignment 1 stays confirmed and assignment 2 stays uncertain
- **WHEN** the organizer uses offline review to confirm assignment 2 by its original number
- **THEN** the CLI records assignment 2 as confirmed without sending another email
