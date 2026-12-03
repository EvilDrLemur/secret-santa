# Proposal

## Why

Two housemates can draw each other when their delivery notes differ. A roster also needs a reliable way to catch the same person entered twice while allowing two people to share an inbox.

## What Changes

- Give each household a stable ID. People with the same household ID stay ineligible to draw each other when their delivery notes differ.
- Give each participant a stable ID. If an ID appears twice, identify it in an error before drawing names, saving assignments, or sending email.
- Allow people with distinct participant IDs to share a contact email. Each gives once and receives once in a valid draw.
- Keep draws saved before roster IDs existed usable for preview, resumed delivery, and offline review. Use each draw’s original pairs, assignment numbers, and delivery progress even if the current roster has changed.

## Capabilities

### New Capabilities

- `roster` covers participant identity, household membership, validation for new draws, and use of saved rosters across the introduction of IDs.

### Modified Capabilities

## Impact

This affects the Python roster definitions, household matching, and the participant snapshots that the CLI saves and reloads. Regression coverage spans new draws and a saved draw in the original format.
