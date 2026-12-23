"""Eseguire dalla radice con Python 3.11, uv e makensis nel PATH."""

import hashlib
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

root = Path.cwd()
dest = root / "dist" / "Equilibra-0.1.0-Windows-x64.exe"
dest.parent.mkdir(exist_ok=True)
if dest.exists():
    raise FileExistsError(dest)
with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    app = work / "payload"
    url = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip"
    archive = work / "python.zip"
    subprocess.run(["curl","-fsSL",url,"-o",str(archive)],check=True)
    if (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        != "009d6bf7e3b2ddca3d784fa09f90fe54336d5b60f0e0f305c37f400bf83cfd3b"
    ):
        raise ValueError("Archivio Python diverso da quello previsto")
    with zipfile.ZipFile(archive) as z:
        z.extractall(app)
    (app / "python311._pth").write_text(
        "python311.zip\n.\npackages\n", encoding="ascii"
    )
    packages = app / "packages"
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--target",
            str(packages),
            "--python-version",
            "3.11",
            "--python-platform",
            "x86_64-pc-windows-msvc",
            "--only-binary",
            ":all:",
            "-r",
            "requirements.txt",
            "greenlet==3.5.6",
        ],
        check=True,
    )
    qt = packages / "PySide6"
    for path in qt.iterdir():
        if (
            path.name
            in {
                "support",
                "translations",
                "plugins",
                "pyside6.abi3.dll",
                "QtCore.pyd",
                "QtGui.pyd",
                "QtWidgets.pyd",
                "Qt6Core.dll",
                "Qt6Gui.dll",
                "Qt6Widgets.dll",
                "Qt6Svg.dll",
            }
            or path.suffix == ".py"
            or path.name.startswith(("msvcp", "vcruntime", "concrt"))
        ):
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    for folder in ["translations", "plugins"]:
        for path in (qt / folder).rglob("*"):
            if path.is_file() and path.name not in {
                "qwindows.dll",
                "qoffscreen.dll",
                "qmodernwindowsstyle.dll",
                "qico.dll",
                "qjpeg.dll",
                "qsvg.dll",
                "qtbase_it.qm",
            }:
                path.unlink()
    shutil.rmtree(packages / "bin", ignore_errors=True)
    for filename in ("LICENSE", "README.md", "main.py"):
        shutil.copyfile(root / filename, app / filename)
    for folder in ("equilibra", "legal"):
        shutil.copytree(
            root / folder,
            app / folder,
            ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc", "._*", ".DS_Store", "*.sqlite*", "*.db", "*.csv"
            ),
        )
    with (work / "remove.nsh").open("w") as f:
        for path in sorted(app.rglob("*"), reverse=True):
            cmd = "RMDir" if path.is_dir() else "Delete"
            name = str(path.relative_to(app)).replace("/", "\\")
            print(f'{cmd} "$INSTDIR\\{name}"', file=f)
    shutil.copyfile(root / "packaging/windows/installer.nsi", work / "installer.nsi")
    subprocess.run(["makensis", "-V2", "installer.nsi"], cwd=work, check=True)
    shutil.copyfile(work / dest.name, dest)
