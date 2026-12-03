## Context

The first preview or send currently takes participants from the Python `EVERYONE` tuple. The CLI holds a lock for the draw name while it checks for saved assignments, creates them if needed, and records delivery progress. Each saved assignment includes both people's contact and household details. This gives the CLI one place to read a roster file and lets subsequent runs work from the saved draw alone.

## Goals / Non-Goals

An organizer can start a draw from a private local file or try the documented preview with fictional data. Both paths use the existing stable-ID matching rules. Changes to matching, SMTP delivery, and the SQLite snapshot format are outside this migration.

## Decisions

### Use dataclasses for people and households

Convert `Person` and `Household` to standard-library dataclasses. Keep their positional constructor arguments, keyword-only read-only IDs, editable contact and delivery fields, and current display strings. Preserve their equality and hashing rules, including the fallback for older saved records without IDs.

`load_roster(path)` reads UTF-8 JSON with `json.load`. Walk the `participants` array in file order and construct each `Person` with its nested `Household`. The same two dataclasses serve the loader, matcher, and saved draws.

Validate the container and field types at the file boundary. Map omitted or null optional fields to `None` and retain supplied strings and lists. Construct a household for each entry, even when IDs repeat. Matching uses the shared ID to exclude housemates, while the saved snapshot keeps each person's own address and note.

Report file read and decode errors with the selected path, malformed JSON with its line and column, and invalid fields with their location and expected type (for example, `participants[1].cc` expects an array of strings). Pass the ordered people to `matchmaker.make_pairs` for ID validity, uniqueness, and household feasibility. Add the path to its validation errors while preserving the entry or household details it reports.

### Choose the input after checking the saved draw

Parse `--roster PATH` as a path value and pass it to `main` through a keyword-only argument defaulting to `Path("roster.json")`. Relative paths use the invocation's working directory. Opening a file during argument parsing would make even an offline review depend on that file.

Inside `open_draw`, read the saved assignments first. Only a first preview or send calls the loader and matcher, then publishes the pairs with the existing atomic `save_pairs` operation. A saved draw or an offline review takes its current path through the CLI. A damaged snapshot reports its existing error. Keep the snapshot reader's compatibility with records written before roster IDs were introduced. Roster errors occur before saving the assignment database, asking for credentials, or opening SMTP.

## Risks / Trade-offs

- The input and snapshot formats describe similar people but accept different historical data. Reuse the domain classes and matcher. Keep validation of new input independent of the legacy snapshot decoder.
- A failed first draw can leave a lock file in `.secret-santa/`. Check for the absence of the named assignment database when testing failure. A corrected roster can then use the same draw name.

## Migration Plan

Organizers with a local Python roster copy their entries into `roster.json` before their next new exchange. Preserve participant and household IDs and file order. Retire the `EVERYONE` setup instructions and document the file format, default path, and override. Add the root-only Git ignore rule `/roster.json` alongside the existing saved-state rule. Ship the proposal's four fictional participants in `examples/roster.json` so the documented dry draw works in a fresh checkout. Existing named draws can be previewed, resumed, or reviewed immediately.
