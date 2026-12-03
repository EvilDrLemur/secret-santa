"""Run the installed CLI with python -m secret_santa."""

from .cli import run_cli

if __name__ == "__main__":
    raise SystemExit(run_cli(prog="python -m secret_santa"))
