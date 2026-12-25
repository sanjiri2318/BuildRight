"""Packs Python for Windows, the packages and BuildRight into payload.tar.xz, which BuildRight.exe carries inside.

    python pack.py WORK_FOLDER          # needs the internet, runs on any system; see README.md
"""
import io
import lzma
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

PYTHON = "3.13.17"
HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
SERVER_ONLY = ("psycopg2-binary", "alembic")                                # PostgreSQL and its migrations are for a server
LIB = "test tkinter idlelib turtledemo ensurepip lib2to3 venv pydoc_data site-packages turtle.py curses dbm".split()
SITE = "bin sqlalchemy/testing numpy/f2py numpy/_pyinstaller PIL/_avif.cp313-win_amd64.pyd PIL/_imagingtk.cp313-win_amd64.pyd".split()


def drop(p: Path) -> None:
    shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)


def main(work: Path) -> None:
    wheels, app = work / "wheels", work / "app"
    wheels.mkdir(parents=True, exist_ok=True)
    if app.exists():
        shutil.rmtree(app)
    runtime = work / f"python-{PYTHON}.zip"
    if not runtime.exists():
        urllib.request.urlretrieve(f"https://api.nuget.org/v3-flatcontainer/python/{PYTHON}/python.{PYTHON}.nupkg", runtime)
    with zipfile.ZipFile(runtime) as z:
        z.extractall(work / "runtime", [n for n in z.namelist() if n.startswith("tools/")])
    tools = work / "runtime" / "tools"
    app.mkdir()
    for f in [tools / "python.exe", tools / "LICENSE.txt", *tools.glob("*.dll")]:
        shutil.copy(f, app)
    shutil.copytree(tools / "Lib", app / "Lib")
    shutil.copytree(tools / "DLLs", app / "DLLs")
    for name in LIB:
        drop(app / "Lib" / name)
    for pattern in ("tcl*", "tk*", "_tkinter*", "_test*", "_ctypes_test*", "*.ico", "*.cat"):
        for f in (app / "DLLs").glob(pattern):
            drop(f)

    needs = [x for x in (BACKEND / "requirements.txt").read_text().split() if not x.startswith(SERVER_ONLY)]
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "-d", wheels, "--platform", "win_amd64", "--python-version", "3.13", "--only-binary=:all:", *needs], check=True)
    site = app / "site"
    for w in wheels.glob("*.whl"):
        with zipfile.ZipFile(w) as z:
            z.extractall(site)
    for name in SITE:
        drop(site / name)
    for d in [d for d in site.rglob("tests") if d.is_dir()]:
        if d.exists():
            shutil.rmtree(d)
    for f in [*app.rglob("*.pyi"), *app.rglob("*.lib"), *app.rglob("*.pyx"), *app.rglob("*.pxd"), *app.rglob("*.h"), *app.rglob("*.c")]:
        f.unlink()

    # only what is needed to run: never this computer's saved houses, key or settings
    shutil.copytree(BACKEND / "app", app / "backend" / "app", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (app / "python313._pth").write_text("Lib\nDLLs\nsite\nbackend\n")          # look for modules here and nowhere else on the computer

    out = HERE / "payload.tar.xz"
    with lzma.open(out, "wb", preset=9 | lzma.PRESET_EXTREME) as x, tarfile.open(fileobj=x, mode="w") as t:
        for f in sorted((f for f in app.rglob("*") if f.is_file()), key=lambda f: (f.suffix, str(f))):      # like beside like packs smaller
            i = tarfile.TarInfo(f.relative_to(app).as_posix())
            i.size = f.stat().st_size
            t.addfile(i, io.BytesIO(f.read_bytes()))
    print(out, round(out.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
