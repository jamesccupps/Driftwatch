"""Updates for the Windows downloads: find a newer release on GitHub, download it, check it, swap it in.

Nothing here runs unless you ask: Help → Check for updates, or the option to check when Driftwatch starts, which is
off unless you turn it on. It talks to GitHub only: the latest release's version and notes
(api.github.com/repos/jamesccupps/Driftwatch/releases/latest), then that release's SHA256SUMS.txt and the file
being updated. The requests carry nothing about you or your files.

A download is installed only if
  - its size and SHA-256 match the release's SHA256SUMS.txt, and
  - Windows says its Authenticode signature is valid, and it's signed by the same publisher as the copy that's
    running: the same certificate subject, under the same root. A copy that isn't signed itself (one you built)
    never installs a download; it shows the release page instead.

How it's swapped in:
  - Driftwatch.exe on its own: the new file is downloaded beside it and checked, the running file is renamed
    Driftwatch.exe.old (Windows lets a running program be renamed, not deleted), the new one takes its name and is
    started. The next start deletes the .old file.
  - The zip's folder build: the zip is downloaded to a folder in %TEMP%, unpacked and checked there, and that copy
    is started with --finish-update. It waits for this one to close, renames the old program's files to *.old,
    copies the new ones in, and starts the updated program; on any failure it puts the old files back and starts
    the old version.
  - Installed with Scoop: Scoop keeps its own copy and checksums, so it says to run `scoop update driftwatch`.
  - Running from source, or not on Windows: it says what's new and links to the release.
Settings and reports live in %APPDATA%\\Driftwatch, never beside the program, so an update doesn't touch them.

What this reads from a release is fixed, because every copy out there reads it: the tag vX.Y.Z, the file names
Driftwatch.exe, Driftwatch-win64.zip and SHA256SUMS.txt, and the zip's Driftwatch/ folder. It never installs an
older version, so a bad release is fixed by publishing a higher one.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlsplit

import driftwatch as dw

REPO = "jamesccupps/Driftwatch"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
EXE, ZIP, SUMS = "Driftwatch.exe", "Driftwatch-win64.zip", "SHA256SUMS.txt"
ZIP_FOLDER = "Driftwatch"
INTERNAL = "_internal"
STAGE_PREFIX = "Driftwatch-update-"
LOG_NAME = "update.log"
PRETEND_ENV = "DRIFTWATCH_PRETEND_VERSION"  # for testing: act as this older version, to update to the real latest

MAX_JSON = 2 << 20
MAX_SUMS = 64 << 10
MAX_FILE = 300 << 20
SPARE_BYTES = 20 << 20
TIMEOUT = 30
HOSTS = ("github.com", "api.github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
VERSION_RE = re.compile(r"^v?(\d{1,4})\.(\d{1,4})\.(\d{1,6})$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

Progress = Callable[[str, Optional[float]], None]


class UpdateError(Exception):
    """Anything that stops an update. The message is shown to the person as it is."""


class RollbackIncomplete(UpdateError):
    """A swap failed and not everything could be put back."""


class Cancelled(UpdateError):
    pass


# ----------------------------------------------------------------------------------------------- versions


def version_tuple(v: str) -> tuple | None:
    m = VERSION_RE.match(str(v or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def current_version() -> str:
    """This copy's version, or DRIFTWATCH_PRETEND_VERSION when it's a valid, lower one (to test an update against
    the real latest release: it only makes this copy think it's older)."""
    fake = os.environ.get(PRETEND_ENV, "")
    ft, real = version_tuple(fake), version_tuple(dw.VERSION)
    if ft and real and ft < real:
        return ".".join(map(str, ft))
    return dw.VERSION


# ----------------------------------------------------------------------------------------------- talking to GitHub


def _allowed(url: str) -> bool:
    u = urlsplit(url)
    return u.scheme == "https" and (u.hostname or "").lower() in HOSTS


class _HttpsToGitHubOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise UpdateError(f"GitHub sent the download somewhere unexpected ({urlsplit(newurl).hostname}); stopped.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str, accept: str = "*/*"):
    if not _allowed(url):
        raise UpdateError(f"not a GitHub address: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": f"Driftwatch/{dw.VERSION} (update check)",
                                               "Accept": accept})
    opener = urllib.request.build_opener(_HttpsToGitHubOnly)
    try:
        return opener.open(req, timeout=TIMEOUT)
    except UpdateError:
        raise
    except OSError as e:  # URLError, HTTPError, timeouts
        raise UpdateError(f"couldn't reach GitHub: {getattr(e, 'reason', None) or e}") from e


def _read(url: str, limit: int, accept: str = "*/*") -> bytes:
    with _open(url, accept) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise UpdateError(f"{url} is bigger than expected; stopped.")
    return data


@dataclass
class Release:
    version: str
    tag: str
    notes: str
    page: str
    assets: dict = field(default_factory=dict)  # name -> (url, size in bytes, or None when GitHub's API didn't say)

    @property
    def newer(self) -> bool:
        a, b = version_tuple(self.version), version_tuple(current_version())
        return bool(a and b and a > b)


def parse_release(data: dict) -> Release:
    """The parts of GitHub's release JSON this uses, each checked: a vX.Y.Z tag, and the three files at exactly the
    addresses this repository's releases have."""
    tag = str(data.get("tag_name") or "")
    vt = version_tuple(tag)
    if not vt or not tag.startswith("v") or data.get("draft") or data.get("prerelease"):
        raise UpdateError(f"the latest release on GitHub isn't one this can install ({tag or 'no tag'}).")
    assets = {}
    for a in data.get("assets") or []:
        name, url, size = a.get("name"), a.get("browser_download_url"), a.get("size")
        if (name in (EXE, ZIP, SUMS) and url == f"{RELEASES}/download/{tag}/{name}"
                and isinstance(size, int) and 0 < size <= MAX_FILE):
            assets[name] = (url, size)
    notes = str(data.get("body") or "").replace("\r\n", "\n").strip()
    return Release(".".join(map(str, vt)), tag, notes[:6000], f"{RELEASES}/tag/{tag}", assets)


def check() -> Release:
    """The latest release. Check .newer before offering it. GitHub's API gives the notes and the files' sizes; it
    allows 60 unauthenticated requests an hour from one address, so when it says no (a shared office or VPN
    address), the release page's address gives the version and the files are checked by SHA-256 alone."""
    try:
        return _check_api()
    except UpdateError as api_error:
        try:
            return _check_page()
        except UpdateError:
            raise api_error from None


def _check_api() -> Release:
    try:
        data = json.loads(_read(API_LATEST, MAX_JSON, "application/vnd.github+json").decode("utf-8"))
    except ValueError as e:
        raise UpdateError("GitHub's answer wasn't readable.") from e
    if not isinstance(data, dict):
        raise UpdateError("GitHub's answer wasn't readable.")
    return parse_release(data)


def _check_page() -> Release:
    with _open(f"{RELEASES}/latest", "text/html") as r:
        final = r.geturl()
    m = re.fullmatch(re.escape(RELEASES) + r"/tag/(v\d{1,4}\.\d{1,4}\.\d{1,6})", final or "")
    if not m:
        raise UpdateError("couldn't tell the latest version from GitHub.")
    tag = m[1]
    return Release(tag[1:], tag, "", f"{RELEASES}/tag/{tag}",
                   {n: (f"{RELEASES}/download/{tag}/{n}", None) for n in (EXE, ZIP, SUMS)})


def parse_sums(text: str) -> dict:
    """sha256sum's format: '<64 hex>  <name>' (or ' *<name>')."""
    out = {}
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and SHA_RE.match(parts[0].lower()):
            out[parts[1].lstrip("*").strip()] = parts[0].lower()
    return out


def sums(rel: Release) -> dict:
    if SUMS not in rel.assets:
        raise UpdateError(f"{rel.tag} has no {SUMS}, so there's nothing to check a download against.")
    return parse_sums(_read(rel.assets[SUMS][0], MAX_SUMS).decode("utf-8", "replace"))


def download(url: str, dest: Path, size: int | None, sha: str, progress: Progress | None = None,
             cancel=None) -> Path:
    """Download to dest, checking the size as it comes (when the release said it) and the SHA-256 at the end. A
    file that doesn't match is deleted."""
    dest = Path(dest)
    h, got = hashlib.sha256(), 0
    limit = size if size is not None else MAX_FILE
    try:
        with _open(url) as r, open(dest, "wb") as out:
            while True:
                if cancel is not None and cancel.is_set():
                    raise Cancelled("update cancelled")
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                got += len(chunk)
                if got > limit:
                    raise UpdateError(f"{dest.name} is bigger than the release says; deleted.")
                h.update(chunk)
                out.write(chunk)
                if progress:
                    if size:
                        progress(f"Downloading {dest.name}: {got >> 20} of {max(1, size >> 20)} MB", got / size)
                    else:
                        progress(f"Downloading {dest.name}: {got >> 20} MB", 0.0)
        if size is not None and got != size:
            raise UpdateError(f"{dest.name} came down incomplete ({got:,} of {size:,} bytes); deleted.")
        if h.hexdigest() != sha:
            raise UpdateError(f"{dest.name} doesn't match the release's SHA-256; deleted.")
    except BaseException:
        try:
            dest.unlink()
        except OSError:
            pass
        raise
    return dest


# ----------------------------------------------------------------------------------------------- signatures


@dataclass(frozen=True)
class Signer:
    subject: str  # the signing certificate's subject, e.g. "CN=…, O=…, C=US"
    root: str     # the subject of the root it chains to


def signer(path) -> Signer | None:
    """Who signed this file, if Windows says the Authenticode signature is valid (the file is unchanged, the
    certificate chains to a trusted root and isn't revoked, and it was in date when signed). None if it isn't
    signed, isn't valid, or this isn't Windows."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes as wt

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    class FileInfo(ctypes.Structure):  # WINTRUST_FILE_INFO
        _fields_ = [("cbStruct", wt.DWORD), ("pcwszFilePath", wt.LPCWSTR), ("hFile", wt.HANDLE),
                    ("pgKnownSubject", ctypes.c_void_p)]

    class TrustData(ctypes.Structure):  # WINTRUST_DATA
        _fields_ = [("cbStruct", wt.DWORD), ("pPolicyCallbackData", ctypes.c_void_p),
                    ("pSIPClientData", ctypes.c_void_p), ("dwUIChoice", wt.DWORD),
                    ("fdwRevocationChecks", wt.DWORD), ("dwUnionChoice", wt.DWORD),
                    ("pFile", ctypes.POINTER(FileInfo)), ("dwStateAction", wt.DWORD),
                    ("hWVTStateData", wt.HANDLE), ("pwszURLReference", wt.LPCWSTR), ("dwProvFlags", wt.DWORD),
                    ("dwUIContext", wt.DWORD), ("pSignatureSettings", ctypes.c_void_p)]

    class FileTime(ctypes.Structure):
        _fields_ = [("lo", wt.DWORD), ("hi", wt.DWORD)]

    class ProvSigner(ctypes.Structure):  # the start of CRYPT_PROVIDER_SGNR
        _fields_ = [("cbStruct", wt.DWORD), ("sftVerifyAsOf", FileTime), ("csCertChain", wt.DWORD),
                    ("pasCertChain", ctypes.c_void_p)]

    class ProvCert(ctypes.Structure):  # the start of CRYPT_PROVIDER_CERT
        _fields_ = [("cbStruct", wt.DWORD), ("pCert", ctypes.c_void_p)]

    wintrust, crypt32 = ctypes.WinDLL("wintrust"), ctypes.WinDLL("crypt32")
    verify = wintrust.WinVerifyTrust
    verify.argtypes, verify.restype = [wt.HWND, ctypes.POINTER(GUID), ctypes.c_void_p], ctypes.c_long
    from_state = wintrust.WTHelperProvDataFromStateData
    from_state.argtypes, from_state.restype = [wt.HANDLE], ctypes.c_void_p
    get_signer = wintrust.WTHelperGetProvSignerFromChain
    get_signer.argtypes, get_signer.restype = [ctypes.c_void_p, wt.DWORD, wt.BOOL, wt.DWORD], ctypes.c_void_p
    name_of = crypt32.CertGetNameStringW
    name_of.argtypes = [ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.LPWSTR, wt.DWORD]
    name_of.restype = wt.DWORD

    action = GUID(0x00AAC56B, 0xCD44, 0x11D0, (ctypes.c_ubyte * 8)(0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))
    fi = FileInfo(ctypes.sizeof(FileInfo), str(Path(path).resolve()), None, None)
    td = TrustData()
    td.cbStruct = ctypes.sizeof(TrustData)
    td.dwUIChoice = 2            # WTD_UI_NONE
    td.fdwRevocationChecks = 1   # WTD_REVOKE_WHOLECHAIN
    td.dwUnionChoice = 1         # WTD_CHOICE_FILE
    td.pFile = ctypes.pointer(fi)
    td.dwStateAction = 1         # WTD_STATEACTION_VERIFY
    td.dwProvFlags = 0x80        # WTD_REVOCATION_CHECK_CHAIN_EXCLUDE_ROOT

    def dn(cert) -> str:
        fmt = wt.DWORD(3)  # CERT_X500_NAME_STR
        buf = ctypes.create_unicode_buffer(1024)
        name_of(cert, 2, 0, ctypes.byref(fmt), buf, 1024)  # CERT_NAME_RDN_TYPE
        return buf.value

    rc = verify(None, ctypes.byref(action), ctypes.byref(td))
    try:
        if rc != 0:
            return None
        prov = from_state(td.hWVTStateData)
        sg = get_signer(prov, 0, False, 0) if prov else None
        if not sg:
            return None
        s = ProvSigner.from_address(sg)
        if s.csCertChain < 1 or not s.pasCertChain:
            return None
        stride = ProvCert.from_address(s.pasCertChain).cbStruct
        leaf = ProvCert.from_address(s.pasCertChain).pCert
        root = ProvCert.from_address(s.pasCertChain + (s.csCertChain - 1) * stride).pCert
        out = Signer(dn(leaf), dn(root))
        return out if out.subject and out.root else None
    finally:
        td.dwStateAction = 2  # WTD_STATEACTION_CLOSE
        verify(None, ctypes.byref(action), ctypes.byref(td))


FILES_KEY = "DriftwatchFiles"  # in the folder build's version resource: folder_digest() of the files beside the exe


def _version_info(path):
    """A program's Windows version resource (Properties → Details) and a function to read values from it, or None.
    It's inside the signed file: a signature covers it."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes as wt
    ver = ctypes.WinDLL("version")
    ver.GetFileVersionInfoSizeW.argtypes, ver.GetFileVersionInfoSizeW.restype = [wt.LPCWSTR, ctypes.c_void_p], wt.DWORD
    ver.GetFileVersionInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p]
    ver.GetFileVersionInfoW.restype = wt.BOOL
    ver.VerQueryValueW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wt.UINT)]
    ver.VerQueryValueW.restype = wt.BOOL
    name = str(Path(path).resolve())
    size = ver.GetFileVersionInfoSizeW(name, None)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(name, 0, size, buf):
        return None

    def query(key: str):
        ptr, n = ctypes.c_void_p(), wt.UINT()
        if not ver.VerQueryValueW(buf, key, ctypes.byref(ptr), ctypes.byref(n)) or not ptr.value or not n.value:
            return None
        return ptr.value, n.value
    return query


def file_version(path) -> tuple | None:
    """The version in a program's version resource, as (major, minor, patch): a signed program can't be passed off
    as another version."""
    import ctypes
    query = _version_info(path)
    got = query and query("\\")
    if not got or got[1] < 52:
        return None
    sig, _struc, ms, ls = (ctypes.c_uint32 * 4).from_address(got[0])
    if sig != 0xFEEF04BD:
        return None
    return (ms >> 16, ms & 0xFFFF, ls >> 16)


def file_string(path, key: str) -> str | None:
    """A string from a program's version resource ("ProductName", FILES_KEY), in its first language."""
    import ctypes
    query = _version_info(path)
    lang = query and query("\\VarFileInfo\\Translation")
    if not lang or lang[1] < 4:
        return None
    code, page = (ctypes.c_uint16 * 2).from_address(lang[0])
    got = query(f"\\StringFileInfo\\{code:04x}{page:04x}\\{key}")
    return ctypes.wstring_at(got[0], got[1]).rstrip("\0") if got else None


def folder_digest(folder) -> str:
    """One SHA-256 for every file in a folder build except Driftwatch.exe: a line "path<TAB>sha256" for each, sorted.
    The build writes it into the exe's version resource (FILES_KEY) before the exe is signed, so the signature
    vouches for the Python and Tcl/Tk files beside it too (outside review, 1.4.1)."""
    folder = Path(folder)
    lines = []
    for f in folder.rglob("*"):
        rel = f.relative_to(folder).as_posix()
        if f.is_file() and rel != EXE:
            h = hashlib.sha256()
            with open(f, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            lines.append(f"{rel}\t{h.hexdigest()}\n")
    return hashlib.sha256("".join(sorted(lines)).encode("utf-8")).hexdigest()


def check_files(exe: Path) -> None:
    """The files unpacked beside a folder build's exe are the ones its signed version resource lists."""
    want = file_string(exe, FILES_KEY)
    if not want:
        raise UpdateError(f"The new {exe.name} doesn't list the files that come with it, so they can't be checked; "
                          "not installed.")
    if folder_digest(exe.parent) != want.strip().lower():
        raise UpdateError(f"The files in {ZIP} aren't the ones the signed {exe.name} lists; not installed.")


def check_download(new: Path, mine: Signer, version: str) -> None:
    """The downloaded program is signed by the same publisher as this one, and is the version the release says: an
    older signed Driftwatch.exe put in a newer release isn't installed (outside review, 1.4.1)."""
    got = signer(new)
    if got is None:
        raise UpdateError(f"Windows says {Path(new).name} isn't validly signed; not installed.")
    if got != mine:
        raise UpdateError(f"{Path(new).name} is signed by {got.subject}, not by the publisher of this copy; "
                          "not installed.")
    fv = file_version(new)
    if fv != version_tuple(version):
        raise UpdateError(f"{Path(new).name} says it's version {'.'.join(map(str, fv)) if fv else 'unknown'}, not "
                          f"{version} as the release says; not installed.")


# ----------------------------------------------------------------------------------------------- this copy


@dataclass
class Layout:
    kind: str                # "onefile", "folder", "scoop", "source" or "other"
    exe: Path | None = None  # the program file
    folder: Path | None = None


def layout() -> Layout:
    if not getattr(sys, "frozen", False):
        return Layout("source")
    exe = Path(sys.executable).resolve()
    parts = [p.lower() for p in exe.parts]
    if any(parts[i] == "scoop" and parts[i + 1] == "apps" for i in range(len(parts) - 1)):
        return Layout("scoop", exe, exe.parent)
    if sys.platform != "win32":
        return Layout("other", exe, exe.parent)
    if (exe.parent / INTERNAL).is_dir():
        return Layout("folder", exe, exe.parent)
    return Layout("onefile", exe, exe.parent)


def can_install(lay: Layout) -> bool:
    return lay.kind in ("onefile", "folder")


def log_path() -> Path:
    return dw.app_dir() / LOG_NAME


def ulog(text: str) -> None:
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except OSError:
        pass


_DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def spawn(args, cwd) -> subprocess.Popen:
    """Start another copy as a program of its own. PYINSTALLER_RESET_ENVIRONMENT tells it it isn't a child of this
    frozen program, or it would try to share this one's unpacked files."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    env.pop(PRETEND_ENV, None)
    kw = {"cwd": str(cwd), "env": env, "close_fds": True, "stdin": subprocess.DEVNULL,
          "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "win32":
        kw["creationflags"] = _DETACHED
    return subprocess.Popen([str(a) for a in args], **kw)


def _retry(fn, tries: int = 40, delay: float = 0.25):
    for i in range(tries):
        try:
            return fn()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(delay)


def _remove(p: Path) -> None:
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    elif p.exists() or p.is_symlink():
        p.unlink()


def writable(folder: Path) -> bool:
    """Whether a file can be made in folder (os.access doesn't see Windows' permissions)."""
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".driftwatch-", suffix=".tmp"):
            return True
    except OSError:
        return False


def _need_room(folder: Path, need: int) -> None:
    free = shutil.disk_usage(folder).free
    if free < need + SPARE_BYTES:
        raise UpdateError(f"not enough free space in {folder}: the update needs {(need + SPARE_BYTES) >> 20} MB, "
                          f"there are {free >> 20} MB.")


# ----------------------------------------------------------------------------------------------- Driftwatch.exe alone


def install_onefile(rel: Release, lay: Layout, progress: Progress | None = None, cancel=None) -> tuple:
    """Download the new Driftwatch.exe beside this one, check it, and swap it in. Returns (the program to start, the
    old one's new name), for undo_onefile if the new one won't start."""
    mine = signer(lay.exe)
    if mine is None:
        raise UpdateError("This copy of Driftwatch isn't signed, so it doesn't install downloads. "
                          "Download the new version from the release page.")
    if EXE not in rel.assets:
        raise UpdateError(f"{rel.tag} has no {EXE}.")
    url, size = rel.assets[EXE]
    sha = sums(rel).get(EXE)
    if not sha:
        raise UpdateError(f"{SUMS} in {rel.tag} has no line for {EXE}.")
    folder = lay.exe.parent
    if not writable(folder):
        raise UpdateError(f"Driftwatch can't write to {folder}. Download the new version from the release page.")
    _need_room(folder, size or 50 << 20)
    new = folder / f"Driftwatch-{rel.version}.download"
    download(url, new, size, sha, progress, cancel)
    try:
        if progress:
            progress("Checking the signature…", None)
        check_download(new, mine, rel.version)
    except BaseException:
        _remove(new)
        raise
    old = folder / (lay.exe.name + ".old")
    if old.exists():
        try:
            _retry(lambda: _remove(old), tries=8)
        except OSError:  # a copy from the last update is still running: put this one aside under another name
            old = folder / f"{lay.exe.name}.{int(time.time())}.old"
    _retry(lambda: lay.exe.rename(old))
    try:
        _retry(lambda: new.rename(lay.exe))
    except BaseException:
        _retry(lambda: old.rename(lay.exe), tries=10)
        _remove(new)
        raise
    ulog(f"update: {dw.VERSION} -> {rel.version}, {lay.exe} swapped (the old one is {old.name})")
    return lay.exe, old


def undo_onefile(exe: Path, old: Path) -> None:
    """Put the old Driftwatch.exe back after a swap whose new program wouldn't start. The new one may be gone already
    (an antivirus quarantined it, the likeliest reason it wouldn't start): then there's nothing to move aside (second
    outside review, 1.4.1)."""
    failed = exe.with_name(exe.name + ".failed")
    if exe.exists():
        if failed.exists():
            _retry(lambda: _remove(failed), tries=8)
        _retry(lambda: exe.rename(failed), tries=10)
    _retry(lambda: old.rename(exe), tries=10)
    ulog(f"update: the new {exe.name} wouldn't start; the old one is back")


# ----------------------------------------------------------------------------------------------- the folder build


def _safe_extract(zp: Path, into: Path) -> None:
    """Unpack the release zip, refusing anything outside its Driftwatch/ folder."""
    into = into.resolve()
    with zipfile.ZipFile(zp) as z:
        total = 0
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ":" in name.split("/")[0] or ".." in name.split("/"):
                raise UpdateError(f"the zip has an unsafe path ({info.filename}); not installed.")
            if not (name == ZIP_FOLDER + "/" or name.startswith(ZIP_FOLDER + "/")):
                raise UpdateError(f"the zip has a file outside {ZIP_FOLDER}/ ({info.filename}); not installed.")
            total += info.file_size
            if total > 4 * MAX_FILE:
                raise UpdateError("the zip unpacks to more than expected; not installed.")
            target = (into / name).resolve()
            if target != into and into not in target.parents:
                raise UpdateError(f"the zip has an unsafe path ({info.filename}); not installed.")
        z.extractall(into)


def stage_dir(version: str) -> Path:
    return Path(tempfile.gettempdir()) / f"{STAGE_PREFIX}{version}"


def stage_folder(rel: Release, lay: Layout, progress: Progress | None = None, cancel=None) -> Path:
    """Download and unpack the new folder build in %TEMP% and check it. Returns its Driftwatch.exe."""
    mine = signer(lay.exe)
    if mine is None:
        raise UpdateError("This copy of Driftwatch isn't signed, so it doesn't install downloads. "
                          "Download the new version from the release page.")
    if ZIP not in rel.assets:
        raise UpdateError(f"{rel.tag} has no {ZIP}.")
    url, size = rel.assets[ZIP]
    sha = sums(rel).get(ZIP)
    if not sha:
        raise UpdateError(f"{SUMS} in {rel.tag} has no line for {ZIP}.")
    if not writable(lay.folder):
        raise UpdateError(f"Driftwatch can't write to {lay.folder}. Download the new version from the release page.")
    stage = stage_dir(rel.version)
    if stage.exists():
        _retry(lambda: _remove(stage), tries=8)
    stage.mkdir(parents=True)
    try:  # anything that fails here leaves nothing behind in %TEMP% (outside review, 1.4.1)
        _need_room(stage, (size or 50 << 20) * 3)
        zp = download(url, stage / ZIP, size, sha, progress, cancel)
        if progress:
            progress("Unpacking…", None)
        _safe_extract(zp, stage / "new")
        zp.unlink()
        new_exe = stage / "new" / ZIP_FOLDER / EXE
        if not new_exe.is_file() or not (new_exe.parent / INTERNAL).is_dir():
            raise UpdateError(f"the zip has no {ZIP_FOLDER}/{EXE} with its {INTERNAL} folder; not installed.")
        if progress:
            progress("Checking the signature…", None)
        check_download(new_exe, mine, rel.version)
        check_files(new_exe)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    ulog(f"update: {dw.VERSION} -> {rel.version} staged in {stage}")
    return new_exe


def swap_in(app_dir: Path, staged: Path) -> None:
    """Replace app_dir's program files with staged's. Only the names in staged are touched: anything else in the
    folder stays. Each item is renamed to <name>.old first and only then copied in; on any failure the copies are
    removed and the .old items renamed back."""
    app_dir, staged = Path(app_dir), Path(staged)
    names = sorted(e.name for e in staged.iterdir())
    need = sum(f.stat().st_size for n in names
               for f in ([staged / n] if (staged / n).is_file() else (staged / n).rglob("*")) if f.is_file())
    _need_room(app_dir, need)
    renamed, placed = [], []
    try:
        for n in names:
            target, old = app_dir / n, app_dir / (n + ".old")
            if old.exists() or old.is_symlink():
                _retry(lambda: _remove(old))
            if target.exists():
                _retry(lambda: target.rename(old))
                renamed.append(n)
            placed.append(n)  # before the copy: a copy that fails half way is removed too
            src = staged / n
            if src.is_dir():
                shutil.copytree(src, target)
            else:
                shutil.copy2(src, target)
    except BaseException as exc:
        stuck = []
        for n in placed:
            try:
                if (app_dir / n).exists():
                    _retry(lambda: _remove(app_dir / n), tries=10)
            except OSError:
                stuck.append(n)
        for n in renamed:
            try:
                _retry(lambda: (app_dir / (n + ".old")).rename(app_dir / n), tries=10)
            except OSError:
                stuck.append(n + ".old")
        if stuck and isinstance(exc, Exception):
            raise RollbackIncomplete(f"{exc}; couldn't put back: {', '.join(stuck)}") from exc
        raise


def wait_for_exit(pid: int, timeout: float = 90.0) -> bool:
    if sys.platform != "win32":
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                os.kill(pid, 0)
            except OSError:
                return True
            time.sleep(0.2)
        return False
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not h:
        return True  # already gone
    try:
        return k32.WaitForSingleObject(h, int(timeout * 1000)) == 0
    finally:
        k32.CloseHandle(h)


def finish_update(app_dir, pid, restart: bool = True) -> int:
    """Run by the staged copy (--finish-update): once the old copy has closed, swap this copy's files into app_dir
    and start the updated program. Returns the exit code."""
    app_dir = Path(app_dir)
    staged = Path(sys.executable).resolve().parent
    ulog(f"update: {dw.VERSION} waiting for {pid} to close")
    if not (app_dir / EXE).is_file() or not (app_dir / INTERNAL).is_dir():
        ulog(f"update: {app_dir} isn't a Driftwatch folder; stopped")
        return 1
    if not wait_for_exit(int(pid)):
        ulog("update: the old copy didn't close; stopped, nothing changed")
        return 1
    try:
        swap_in(app_dir, staged)
    except RollbackIncomplete as e:
        ulog(f"update: FAILED, and the old version couldn't all be put back: {e}. Download it again from {RELEASES}")
        return 1
    except Exception as e:  # noqa: BLE001 - whatever it was, the old version is back
        ulog(f"update: failed, the old version is back: {e}")
        if restart:
            spawn([app_dir / EXE, "--update-failed"], app_dir)
        return 1
    ulog(f"update: done, {app_dir} is {dw.VERSION}")
    if restart:
        spawn([app_dir / EXE, "--updated"], app_dir)
    return 0


SHIPPED = (EXE, INTERNAL, "README.md", "LICENSE", "CHANGELOG.md", "REVIEW.md")
_LEFTOVER_RE = re.compile(r"^(?:Driftwatch\.exe\.\d+\.old|Driftwatch-\d{1,4}\.\d{1,4}\.\d{1,6}\.download)$")


def cleanup(lay: Layout | None = None, after_update: bool = False) -> None:
    """What an update leaves behind. Always: half-finished downloads beside the program and staging folders in
    %TEMP% (not one this copy runs from), and a Driftwatch.exe.failed that undo_onefile set aside. After an update
    (--updated), also the previous version's <name>.old
    files, and only the names Driftwatch ships: never a rollback's leftovers or anything of yours. Anything still in
    use is left for next time."""
    lay = lay or layout()
    # Driftwatch.exe on its own leaves only Driftwatch.exe.old, the version before, whatever happened: it can go at
    # any start. The folder build's *.old can be a failed rollback's, so only after an update that worked.
    remove_old = after_update or lay.kind == "onefile"
    if lay.kind in ("onefile", "folder") and lay.folder is not None:
        try:
            for p in lay.folder.iterdir():
                old_one = p.name.endswith(".old") and (p.name[:-4] in SHIPPED or bool(_LEFTOVER_RE.match(p.name)))
                if lay.kind == "onefile":
                    old_one = old_one and p.name.startswith(EXE + ".")
                failed = lay.kind == "onefile" and p.name == EXE + ".failed"  # a new version that wouldn't start
                if (remove_old and old_one) or failed or (_LEFTOVER_RE.match(p.name) and p.name.endswith(".download")):
                    try:
                        _remove(p)
                    except OSError:
                        pass
        except OSError:
            pass
    me = Path(sys.executable).resolve()
    try:
        for p in Path(tempfile.gettempdir()).glob(STAGE_PREFIX + "*"):
            if p.is_dir() and p not in me.parents:
                shutil.rmtree(p, ignore_errors=True)
    except OSError:
        pass


def scoop_command() -> str:
    return "scoop update driftwatch"
