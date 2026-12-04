import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest


def test_wheel_excludes_exchange_files(tmp_path):
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("Building the wheel requires uv")

    root = Path(__file__).resolve().parents[1]
    shutil.copy(root / "pyproject.toml", tmp_path)
    shutil.copy(root / "README.md", tmp_path)
    package = tmp_path / "secret_santa"
    package.mkdir()
    sources = list((root / "secret_santa").glob("*.py"))
    for source in sources:
        shutil.copy(source, package)

    for filename in (
        "roster.json",
        "winter.json",
        ".secret-santa/draw-example.sqlite3",
    ):
        canary = package / filename
        canary.parent.mkdir(exist_ok=True)
        canary.write_text("fictional exchange data", encoding="utf-8")

    subprocess.run(
        [uv, "build", "--wheel", "--python", sys.executable], cwd=tmp_path, check=True
    )
    (wheel,) = (tmp_path / "dist").glob("*.whl")
    with ZipFile(wheel) as archive:
        packaged = {
            name for name in archive.namelist() if name.startswith("secret_santa/")
        }
    assert packaged == {f"secret_santa/{source.name}" for source in sources}
