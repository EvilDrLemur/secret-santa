# Secret Santa

This Python CLI draws one gift recipient per participant, excludes members of the giver’s household, and optionally emails each giver their assignment. Every invocation draws again. A live run after a preview can produce different assignments.

## Where to work

- [secret_santa.py](secret_santa.py) owns argument parsing, orchestration, the printed assignment table, and Gmail delivery.
- [santa_common/AGENTS.md](santa_common/AGENTS.md) covers the Python roster, household comparison, pairing retries, and email construction.
- [test/AGENTS.md](test/AGENTS.md) covers the pytest fixtures, the email snapshot, and how to update it.

## Setup and checks

Run these commands from the repository root. [pyproject.toml](pyproject.toml) declares Python `^3.10`. Python 3.11 and Poetry 1.8 work with the checked-in [poetry.lock](poetry.lock). If you need Poetry, `uv tool install --python 3.11 'poetry>=1.8,<2'` installs it separately from the project. Ask before adding a production dependency.

```sh
poetry install --no-root
poetry run python -m pytest
poetry run python secret_santa.py --help
```

Run `pre-commit run --all-files` for repository checks. [.pre-commit-config.yaml](.pre-commit-config.yaml) defines file checks, selected Ruff correctness rules, and a check for literal email addresses in [.vscode/launch.json](.vscode/launch.json). Keep the debugger’s sender address in its input prompt.

## Previewing a draw

Use `poetry run python secret_santa.py --sender-email sender@example.invalid` for a dry run. The sender argument is required even in preview mode. The checked-in `EVERYONE` roster is empty, so a fresh checkout logs an error and exits with status 1. With a populated roster, the preview prints names, giver contact details, and assignments. Use fictional data in examples and test output.

Reserve `--send-emails` for an explicitly requested live draw. It prompts for the sender’s password and sends through Gmail over SMTP SSL on port 465.
