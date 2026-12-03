# Design

## Context

The checkout contains a script named `secret_santa.py` and a sibling `santa_common` package. The draw database stores participant snapshots as JSON. Those snapshots contain roster fields and IDs, so moving the Python classes requires no data migration.

## Goals / Non-Goals

Keep the root command, callable `secret_santa.main`, CLI options, and on-disk draw format usable. Row 8 owns CI automation.

## Decisions

- Put the runtime in a flat `secret_santa/` package. Select this directory explicitly in Poetry because the checkout also contains a file with the same import name. Package-relative imports allow the wheel to run independently.
- Use one parser in `cli.run_cli`. Both the root script and `secret_santa/__main__.py` propagate its return code. Configure logging when the CLI is invoked so importing a model leaves the host application's logging alone.
- Keep the draw lock, preview table, send selection, and offline review in `cli.py`. Move the password prompt, Gmail connection, envelope construction, and per-message status transitions together into `delivery.py`. Preview and delivery use the same recipient list. Keep the matching, roster, storage, and rendering modules intact during the move.

## Risks / Trade-offs

A source checkout on the import path can hide an incomplete wheel. Build and install the wheel in a fresh environment, verify the import comes from that environment, and exercise the installed module in an exchange directory outside the repository. Cover the extraction of SMTP delivery with the existing mocked rejection, disconnect, retry, and offline review tests.
