# Package the Secret Santa CLI

## Why

Organizers currently need a source checkout to run the draw. Installing the wheel should let them run the same CLI from the directory where they keep their roster and saved draws.

## What Changes

- Provide `python -m secret_santa` from the installed wheel and keep the repository's `python secret_santa.py` launcher.
- Move the roster, matching, storage, and email modules into the package. Give CLI orchestration and SMTP delivery their own modules.
- Document both entry points and verify the wheel in a clean environment outside the checkout.

## Capabilities

### New Capabilities

- `cli-distribution` covers installed and source-checkout entry points and their shared working-directory behavior.

### Modified Capabilities

## Impact

Update Poetry's package selection, internal imports, test doubles, and the project and test guides. The existing roster and assignment-email specs apply to both entry points.
