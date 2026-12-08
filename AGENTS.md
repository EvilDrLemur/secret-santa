# Secret Santa

This Python CLI draws one gift recipient per participant, excludes members of the giver’s household, and optionally emails each giver their assignment. The first preview or send saves a named draw. Later invocations reuse its roster, assignments, and delivery progress.

## Where to work

- The root script and the installed `python -m secret_santa` entry point call the same argument parser. [Root launcher](secret_santa.py) · [Module launcher](secret_santa/__main__.py)
- The package guide covers CLI orchestration, roster loading, matching, saved draws, email rendering, and SMTP delivery. [Package guide](secret_santa/AGENTS.md)
- [test/AGENTS.md](test/AGENTS.md) covers the interrupted-send regression test, pytest fixtures, and email snapshot.

## Setup and checks

Run these commands from the repository root with uv. The package requires Python 3.13 or later. [.python-version](.python-version) selects Python 3.15 for the checkout and [uv.lock](uv.lock) records the resolved dependencies. Ask before adding a production dependency.

```sh
uv sync --locked
uv run --locked python -m pytest
uv run --locked python secret_santa.py --help
uv run --locked python -m secret_santa --help
```

Run `pre-commit install` once to enable the hooks on commits. Run `pre-commit run --all-files` to apply Ruff formatting and run the repository checks. [.pre-commit-config.yaml](.pre-commit-config.yaml) defines file checks, selected Ruff correctness rules, strict mypy for the email workflow, and a check for literal email addresses in [.vscode/launch.json](.vscode/launch.json). Run `uv run --locked mypy` to repeat the type check on its own. Keep the debugger’s sender address in its input prompt.

For packaging changes, build the wheel and run its module launcher from outside the checkout in a fresh environment. [Wheel verification](README.md#verify-the-built-wheel)

## Previewing a draw

Run the fictional preview from the repository root.

```sh
uv run --locked python secret_santa.py --roster examples/roster.json --draw example --sender-email organizer@example.invalid
```

A new draw reads `roster.json` from the working directory by default. Git ignores that filename throughout the checkout except for the tracked fictional `examples/roster.json`. Keep differently named private rosters under the ignored `.secret-santa/` directory when working in the checkout. The default draw name is `default` and `--draw NAME` selects a separate exchange. Keep the same working directory across runs. A saved draw uses the roster, assignments, and progress in its Git-ignored `.secret-santa/` directory, even if the original JSON is missing. Use fictional data in examples and test output.

Reserve `--send-emails` for an explicitly requested live draw. It sends pending assignments through Gmail over SMTP SSL on port 465. A lost SMTP reply can leave a message uncertain. Use the printed assignment ID and the offline review commands after checking its delivery. [Recovery instructions](README.md#recovering-an-interrupted-send)
