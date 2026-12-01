"""Build, test and package the Windows downloads (release.yml runs it on a Windows runner).

    python -I packaging/build_windows.py --build      PyInstaller: dist/Driftwatch.exe (one file, no console) and
                                                      dist/folder/Driftwatch/ (the program and its files, for the zip)
    python -I packaging/build_windows.py --test       both open their window and close; the exe runs an audit
    python -I packaging/build_windows.py --package    dist/Driftwatch-win64.zip and dist/SHA256SUMS.txt

Standard library only, like Driftwatch. The build tools are pinned by version and hash in
packaging/requirements-*.txt.

Antivirus scanners (Microsoft Defender's machine-learning check among them) flag new PyInstaller programs often,
because so much malware is built the same way. What this build does about it, short of code signing:
  - PyInstaller's bootloader, the small program at the front of the exe, is compiled from source on the build machine
    (release.yml), so it isn't the byte-for-byte loader every other PyInstaller program ships;
  - the zip holds a one-folder build: an exe that runs in place, without unpacking itself to a temp folder first;
  - no UPX packing, and a full version resource (Properties → Details).

The folder build's exe also carries, in its version resource, one SHA-256 of every file beside it
(driftwatch_update.folder_digest). The exe is signed after that, so the signature vouches for _internal too, and the
updater checks it before running a new version. PyInstaller writes the version resource as it builds, so the folder
is built twice: the files from the first build, the exe from the second, which lists them.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
EXE = DIST / "Driftwatch.exe"
FOLDER = DIST / "folder" / "Driftwatch"      # the one-folder build that goes in the zip
DOCS = ("README.md", "LICENSE", "REVIEW.md", "CHANGELOG.md")   # in the zip beside the program


def updater():
    """driftwatch_update, for folder_digest and the version resource reader: the build and the updater use the same
    code. (-I leaves this folder off sys.path.)"""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import driftwatch_update
    return driftwatch_update


def version() -> str:
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "driftwatch.py").read_text(encoding="utf-8"), re.M)
    return m.group(1)


def version_file(v: str, files: str = "") -> Path:
    """A Windows version resource, so Properties → Details names the program and its version. files: the folder
    build's folder_digest, for the updater."""
    parts = [int(x) for x in v.split(".")] + [0]
    t = (ROOT / "build")
    t.mkdir(exist_ok=True)
    p = t / ("version_info_folder.txt" if files else "version_info.txt")
    extra = f"\n      StringStruct('{updater().FILES_KEY}', '{files}')," if files else ""
    p.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tuple(parts[:4])}, prodvers={tuple(parts[:4])}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'James Cupps'),
      StringStruct('FileDescription', 'Driftwatch'),
      StringStruct('FileVersion', '{v}'),
      StringStruct('InternalName', 'Driftwatch'),
      StringStruct('LegalCopyright', 'Copyright (c) 2026 James Cupps. MIT license.'),
      StringStruct('OriginalFilename', 'Driftwatch.exe'),
      StringStruct('ProductName', 'Driftwatch'),
      StringStruct('ProductVersion', '{v}'),{extra}])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
""", encoding="utf-8")
    return p


def bootloader_note() -> None:
    """Which bootloader PyInstaller will use, with its hash, so the build log shows it was compiled here."""
    import PyInstaller
    d = Path(PyInstaller.__file__).parent / "bootloader" / "Windows-64bit-intel"
    for name in ("runw.exe", "run.exe"):
        f = d / name
        if f.exists():
            print(f"bootloader {name}: {hashlib.sha256(f.read_bytes()).hexdigest()}  ({f.stat().st_size} bytes)")


def pyinstaller(v: str, mode: str, dist: Path, name: str, files: str = "") -> None:
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--noupx",
                    "--name", "Driftwatch", "--icon", str(ROOT / "packaging" / "driftwatch.ico"),
                    "--version-file", str(version_file(v, files)), mode, "--distpath", str(dist),
                    "--workpath", str(ROOT / "build" / f"pyi-{name}"), "--specpath", str(ROOT / "build" / name),
                    str(ROOT / "driftwatch_gui.py")], check=True, cwd=ROOT)


def build() -> None:
    v = version()
    bootloader_note()
    pyinstaller(v, "--onefile", DIST, "onefile")
    print(f"built {EXE} ({EXE.stat().st_size / 1e6:.1f} MB), version {v}")
    # the folder build: its files, then an exe that lists them
    pyinstaller(v, "--onedir", FOLDER.parent, "folder")
    for name in DOCS:
        shutil.copyfile(ROOT / name, FOLDER / name)
    digest = updater().folder_digest(FOLDER)
    second = ROOT / "build" / "folder-listed"
    shutil.rmtree(second, ignore_errors=True)
    pyinstaller(v, "--onedir", second, "folder-listed", files=digest)
    shutil.copyfile(second / "Driftwatch" / "Driftwatch.exe", FOLDER / "Driftwatch.exe")
    print(f"built {FOLDER} ({sum(f.stat().st_size for f in FOLDER.rglob('*') if f.is_file()) / 1e6:.1f} MB), "
          f"its files {digest}")


def check_listed() -> None:
    """The folder build's exe lists exactly the files beside it, and says its version, as the updater will check."""
    du = updater()
    exe = FOLDER / "Driftwatch.exe"
    listed, have = du.file_string(exe, du.FILES_KEY), du.folder_digest(FOLDER)
    if listed != have:
        raise SystemExit(f"{exe} lists files {listed}, but the folder holds {have}")
    for f in (EXE, exe):
        if du.file_version(f) != du.version_tuple(version()):
            raise SystemExit(f"{f} says version {du.file_version(f)}, expected {version()}")
    print(f"folder build: the exe lists its {sum(1 for f in FOLDER.rglob('*') if f.is_file()) - 1} files; "
          f"both exes say {version()}")


def test() -> None:
    """The exe as a person would use it: the window opens and closes, and the command line writes a report."""
    check_listed()
    with tempfile.TemporaryDirectory() as home:
        env = dict(__import__("os").environ, DRIFTWATCH_HOME=home)
        for exe in (EXE, FOLDER / "Driftwatch.exe"):
            r = subprocess.run([str(exe), "--selftest"], env=env, timeout=120)
            if r.returncode != 0:
                raise SystemExit(f"{exe.name} --selftest exited {r.returncode}")
            print(f"window ({exe.relative_to(DIST)}): opened and closed")
        out = Path(home) / "smoke" / "report.html"
        r = subprocess.run([str(EXE), "--cli", "--repos", str(ROOT), "--all-commits", "-o", str(out)], env=env, timeout=600)
        if r.returncode != 0 or not out.exists():
            raise SystemExit(f"--cli audit failed (exit {r.returncode})")
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        if data.get("version") != version():
            raise SystemExit(f"the exe reports version {data.get('version')}, expected {version()}")
        print(f"command line: audited this repository, {len(data['findings'])} findings, report written")
    check_listed()  # running them changed nothing in the folder


def package() -> None:
    z = DIST / "Driftwatch-win64.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(FOLDER.rglob("*")):  # the docs are in the folder, listed with the rest
            if f.is_file():
                zf.write(f, "Driftwatch/" + f.relative_to(FOLDER).as_posix())
    lines = []
    for f in (EXE, z):
        lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}")
    (DIST / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print((DIST / "SHA256SUMS.txt").read_text())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--package", action="store_true")
    a = ap.parse_args()
    if a.build:
        build()
    if a.test:
        test()
    if a.package:
        package()
