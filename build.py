"""Build nativa in una cartella nuova. Non sostituisce build precedenti."""

import importlib.metadata as meta
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

out = Path("dist") / datetime.now().strftime("%Y%m%d-%H%M%S")
work = Path("build") / out.name
notices = work / "licenses"
notices.mkdir(parents=True)
shutil.copytree("legal", notices / "legal")
migration_files = work / "migrations"
shutil.copytree(
    "equilibra/migrations",
    migration_files,
    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
)
for dist in meta.distributions():
    for item in dist.files or []:
        if any(
            s in item.name.lower() for s in ("license", "copying", "notice")
        ) and item.suffix.lower() not in (".py", ".pyc", ".so", ".dll"):
            dest = notices / dist.name / str(item).replace("../", "")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(item), dest)
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--windowed",
        "--onedir",
        "--name",
        "Equilibra",
        "--distpath",
        str(out),
        "--workpath",
        str(work),
        "--specpath",
        str(work),
        "--osx-bundle-identifier",
        "local.equilibra.desktop",
        "--add-data",
        f"{Path('LICENSE').resolve()}:.",
        "--add-data",
        f"{Path('README.md').resolve()}:.",
        "--add-data",
        f"{notices.resolve()}:licenses",
        "--add-data",
        f"{migration_files.resolve()}:equilibra/migrations",
        "--hidden-import",
        "sqlalchemy.dialects.sqlite",
        str(Path("main.py").resolve()),
    ],
    check=True,
)
