# Stable roster IDs

## Context

`Household` and `Person` currently compare hashes of descriptive fields. The matcher groups by household, so a change to delivery notes can split a household. The CLI imports the Python roster at startup, then opens the named draw. Only a new draw calls `make_pairs`. Saved assignments already contain separate giver and receiver JSON snapshots and an integer assignment number used for delivery and review.

## Goals / Non-Goals

The boundary for roster validation is the first draw from a Python roster. After that, the saved assignments supply everything needed for delivery. The behavior contract is in the [roster spec](specs/roster/spec.md).

The future JSON roster import and changes to email rendering belong to separate roadmap rows.

## Decisions

### Give each roster entry an explicit key

Add keyword-only `household_id` to `Household` and `participant_id` to `Person`, after their existing positional parameters. The organizer chooses each ID and keeps it when changing a name, address, email, or note. Generating IDs on import would give the same roster different identities on the next run.

Default both keywords to `None` so existing Python rosters can still be imported for preview, resume, or review of a saved draw. Require IDs for a new draw. Use case-sensitive strings, reject empty IDs and surrounding whitespace, and keep a separate namespace for each kind of ID. Make the IDs read-only after construction while leaving delivery fields editable.

For two identified objects of the same kind, compare the ID values directly and hash that same identity key. For two older objects without IDs, preserve the existing field-based equality using the underlying values. An identified object and an unidentified object compare unequal. Comparing hash results alone can conflate unrelated values.

### Validate once, before selecting recipients

In `make_pairs`, use the existing pass over the ordered roster to validate both IDs, track seen participant IDs, and group indices by household ID. Report a repeated participant ID in the error. A repeated household ID is expected, and a shared email is valid. If a required ID is missing or invalid, identify the roster entry and field so the organizer can fix it.

Finish this pass before feasibility checks or randomization. The existing household-block rotation then uses the resulting groups. This protects both direct matcher calls and the CLI’s first preview or send. With an invalid roster, the CLI can acquire its usual lock but must return before saving the assignment database or prompting for SMTP credentials.

### Store IDs with each new snapshot

Add `participant_id` beside the participant fields and `household_id` inside the household object in both giver and receiver JSON. This preserves identity after reload even when participants share contact details. SQLite already stores both snapshots, so the change fits its current tables. The integer assignment number continues to identify a delivery for `--confirm` and `--retry`.

On read, accept the original snapshot shape with both ID fields absent. For snapshots carrying IDs, require a valid pair of fields and retain the existing contact-data checks. Load legacy rows directly with their saved pairs and statuses. Inferring missing IDs from names, addresses, or the current roster could associate an old delivery with the wrong person.

## Risks / Trade-offs

- An organizer can mistype a household ID and create an unintended household. Use a fictional example showing two housemates sharing a household ID, and encourage reusing the same household entry where delivery details agree.
- A test that creates an “old” draw with the current writer can miss a compatibility break. Construct the legacy fixture independently with the original SQLite tables and literal pre-ID JSON.

## Migration Plan

Before starting a new exchange, add IDs to the local Python roster. Existing named draws can be previewed, resumed, and reviewed immediately after upgrade. Opening an old draw requires no backfill, and recording a delivery changes only its status.

The previous release can resume draws with the original JSON shape. Its decoder rejects the added fields in new-format draws. If the application is rolled back, use an ID-aware version to finish any exchange created after the upgrade, preserving its latest delivery state.
