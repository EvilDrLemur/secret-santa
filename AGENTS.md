# Secret Santa

This Python CLI draws one gift recipient per participant, excludes members of the giver’s household, and optionally emails each giver their assignment. The first preview or send saves a named draw. Later invocations reuse its roster, assignments, and delivery progress.

## Where to work

- [secret_santa.py](secret_santa.py) owns argument parsing, orchestration, the printed assignment table, and Gmail delivery.
- [santa_common/AGENTS.md](santa_common/AGENTS.md) covers the Python roster, matching, saved draw storage, and email construction.
- [test/AGENTS.md](test/AGENTS.md) covers the interrupted-send regression test, pytest fixtures, and email snapshot.

## Setup and checks

Run these commands from the repository root. [pyproject.toml](pyproject.toml) declares Python `^3.10`. Python 3.11 and Poetry 1.8 work with the checked-in [poetry.lock](poetry.lock). If you need Poetry, `uv tool install --python 3.11 'poetry>=1.8,<2'` installs it separately from the project. Ask before adding a production dependency.

```sh
poetry install --no-root
poetry run python -m pytest
poetry run python secret_santa.py --help
```

Run `pre-commit run --all-files` for repository checks. [.pre-commit-config.yaml](.pre-commit-config.yaml) defines file checks, selected Ruff correctness rules, and a check for literal email addresses in [.vscode/launch.json](.vscode/launch.json). Keep the debugger’s sender address in its input prompt.

## Previewing a draw

Use `poetry run python secret_santa.py --sender-email sender@example.invalid` for a preview. A new draw requires a populated `EVERYONE` roster. The default name is `default` and `--draw NAME` selects a separate exchange. Keep the working directory consistent across runs because the private state lives in its Git-ignored `.secret-santa/` directory. Use fictional data in examples and test output.

Reserve `--send-emails` for an explicitly requested live draw. It sends pending assignments through Gmail over SMTP SSL on port 465. A lost SMTP reply can leave a message uncertain. Use the printed assignment ID and the offline review commands after checking its delivery. [Recovery instructions](README.md#recovering-an-interrupted-send)
