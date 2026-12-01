"""The updater (driftwatch_update.py): what it accepts from GitHub, what it checks before installing, how it swaps a
new version in and puts the old one back. GitHub and Windows' signature check are stood in for, except in
SignatureTest, which asks Windows about real files."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import driftwatch as dw  # noqa: E402
import driftwatch_update as du  # noqa: E402

TAG = "v9.9.9"
DL = f"{du.RELEASES}/download/{TAG}/"
ME = du.Signer("CN=Driftwatch Test, O=Test, C=US", "CN=Test Root")


def release_json(**over):
    d = {"tag_name": TAG, "draft": False, "prerelease": False, "body": "**New.** Things.",
         "assets": [{"name": n, "browser_download_url": DL + n, "size": 10} for n in (du.EXE, du.ZIP, du.SUMS)]}
    d.update(over)
    return d


class FakeGitHub:
    """Stands in for du._open: serves bytes by URL."""

    def __init__(self, files: dict):
        self.files, self.asked = files, []

    def __call__(self, url, accept="*/*"):
        self.asked.append(url)
        if url not in self.files:
            raise du.UpdateError(f"couldn't reach GitHub: 404 {url}")
        return io.BytesIO(self.files[url])


def a_release(files: dict) -> tuple:
    """A Release offering files {name: bytes}, its SHA256SUMS.txt, and a FakeGitHub serving them."""
    sums = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in files.items()).encode()
    assets = {n: (DL + n, len(b)) for n, b in files.items()}
    assets[du.SUMS] = (DL + du.SUMS, len(sums))
    served = {DL + n: b for n, b in files.items()}
    served[DL + du.SUMS] = sums
    return du.Release("9.9.9", TAG, "", f"{du.RELEASES}/tag/{TAG}", assets), FakeGitHub(served)


class VersionTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(du.version_tuple("v1.4.0"), (1, 4, 0))
        self.assertEqual(du.version_tuple("1.10.2"), (1, 10, 2))
        self.assertIsNone(du.version_tuple("1.4"))
        self.assertIsNone(du.version_tuple("v1.4.0-beta"))
        self.assertGreater(du.version_tuple("1.10.0"), du.version_tuple("1.9.9"))

    def test_pretend_version_only_goes_down(self):
        with mock.patch.dict(os.environ, {du.PRETEND_ENV: "0.0.1"}):
            self.assertEqual(du.current_version(), "0.0.1")
        with mock.patch.dict(os.environ, {du.PRETEND_ENV: "99.0.0"}):
            self.assertEqual(du.current_version(), dw.VERSION)
        with mock.patch.dict(os.environ, {du.PRETEND_ENV: "nonsense"}):
            self.assertEqual(du.current_version(), dw.VERSION)


class ReleaseTest(unittest.TestCase):
    def test_reads_a_release(self):
        rel = du.parse_release(release_json())
        self.assertEqual((rel.version, rel.tag), ("9.9.9", TAG))
        self.assertEqual(set(rel.assets), {du.EXE, du.ZIP, du.SUMS})
        self.assertTrue(rel.newer)
        self.assertEqual(rel.page, f"{du.RELEASES}/tag/{TAG}")

    def test_files_only_from_this_repositorys_release(self):
        bad = release_json(assets=[
            {"name": du.EXE, "browser_download_url": "https://github.com/someone/else/releases/download/v9.9.9/"
                                                     "Driftwatch.exe", "size": 10},
            {"name": du.ZIP, "browser_download_url": DL.replace(TAG, "v1.0.0") + du.ZIP, "size": 10},
            {"name": du.SUMS, "browser_download_url": DL + du.SUMS, "size": du.MAX_FILE + 1},
            {"name": "other.exe", "browser_download_url": DL + "other.exe", "size": 10}])
        self.assertEqual(du.parse_release(bad).assets, {})

    def test_refuses_drafts_prereleases_and_odd_tags(self):
        for over in ({"prerelease": True}, {"draft": True}, {"tag_name": "1.4.0"}, {"tag_name": "v1.4"},
                     {"tag_name": "latest"}):
            with self.assertRaises(du.UpdateError, msg=over):
                du.parse_release(release_json(**over))

    def test_same_or_older_isnt_newer(self):
        self.assertFalse(du.parse_release(release_json(tag_name="v" + dw.VERSION)).newer)
        self.assertFalse(du.parse_release(release_json(tag_name="v0.0.1")).newer)

    def test_check_reads_githubs_answer(self):
        gh = FakeGitHub({du.API_LATEST: json.dumps(release_json()).encode()})
        with mock.patch.object(du, "_open", gh):
            self.assertEqual(du.check().version, "9.9.9")
        gh = FakeGitHub({du.API_LATEST: b"<html>rate limited</html>"})
        with mock.patch.object(du, "_open", gh), self.assertRaises(du.UpdateError):
            du.check()

    def test_falls_back_to_the_release_page_when_the_api_says_no(self):
        class Page(io.BytesIO):
            def geturl(self):
                return f"{du.RELEASES}/tag/{TAG}"

        def gh(url, accept="*/*"):
            if url == du.API_LATEST:
                raise du.UpdateError("couldn't reach GitHub: rate limit exceeded")
            if url == f"{du.RELEASES}/latest":
                return Page(b"<html>")
            raise du.UpdateError("404")
        with mock.patch.object(du, "_open", gh):
            rel = du.check()
        self.assertEqual(rel.version, "9.9.9")
        self.assertEqual(rel.assets[du.EXE], (DL + du.EXE, None))

        def nothing(url, accept="*/*"):
            raise du.UpdateError("couldn't reach GitHub: offline")
        with mock.patch.object(du, "_open", nothing), self.assertRaises(du.UpdateError) as e:
            du.check()
        self.assertIn("offline", str(e.exception))

    def test_sums(self):
        h = "a" * 64
        self.assertEqual(du.parse_sums(f"{h}  Driftwatch.exe\n{h.upper()} *Driftwatch-win64.zip\nnot a line\n"),
                         {"Driftwatch.exe": h, "Driftwatch-win64.zip": h})

    def test_only_https_to_github(self):
        self.assertTrue(du._allowed("https://github.com/x"))
        self.assertTrue(du._allowed("https://release-assets.githubusercontent.com/x"))
        self.assertFalse(du._allowed("http://github.com/x"))
        self.assertFalse(du._allowed("https://github.com.evil.example/x"))
        self.assertFalse(du._allowed("file:///C:/x"))
        h = du._HttpsToGitHubOnly()
        with self.assertRaises(du.UpdateError):
            h.redirect_request(None, None, 302, "Found", {}, "https://evil.example/Driftwatch.exe")
        with self.assertRaises(du.UpdateError):
            du._open("https://evil.example/x")


class DownloadTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_checks_size_and_sha256(self):
        body = b"new program" * 1000
        gh = FakeGitHub({DL + "f": body})
        with mock.patch.object(du, "_open", gh):
            out = du.download(DL + "f", self.d / "f", len(body), hashlib.sha256(body).hexdigest())
            self.assertEqual(out.read_bytes(), body)
            with self.assertRaises(du.UpdateError):
                du.download(DL + "f", self.d / "g", len(body), "0" * 64)
            self.assertFalse((self.d / "g").exists(), "a file that doesn't match is deleted")
            with self.assertRaises(du.UpdateError):
                du.download(DL + "f", self.d / "h", len(body) - 1, hashlib.sha256(body).hexdigest())
            self.assertFalse((self.d / "h").exists())
            with self.assertRaises(du.UpdateError):
                du.download(DL + "f", self.d / "i", len(body) + 1, hashlib.sha256(body).hexdigest())
            self.assertFalse((self.d / "i").exists())

    def test_without_a_size_the_sha256_decides(self):
        body = b"new program"
        with mock.patch.object(du, "_open", FakeGitHub({DL + "f": body})):
            self.assertEqual(du.download(DL + "f", self.d / "f", None, hashlib.sha256(body).hexdigest()).read_bytes(),
                             body)
            with self.assertRaises(du.UpdateError):
                du.download(DL + "f", self.d / "g", None, "0" * 64)
        self.assertFalse((self.d / "g").exists())

    def test_cancel(self):
        import threading
        stop = threading.Event()
        stop.set()
        with mock.patch.object(du, "_open", FakeGitHub({DL + "f": b"x" * 100})), self.assertRaises(du.Cancelled):
            du.download(DL + "f", self.d / "f", 100, "0" * 64, cancel=stop)
        self.assertFalse((self.d / "f").exists())


class LayoutTest(unittest.TestCase):
    def frozen(self, exe, platform="win32"):
        return mock.patch.multiple(du.sys, frozen=True, executable=str(exe), platform=platform, create=True)

    def test_layouts(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        self.assertEqual(du.layout().kind, "source")
        (d / "one").mkdir()
        with self.frozen(d / "one" / du.EXE):
            self.assertEqual(du.layout().kind, "onefile")
        (d / "folder" / du.INTERNAL).mkdir(parents=True)
        with self.frozen(d / "folder" / du.EXE):
            self.assertEqual(du.layout().kind, "folder")
        (d / "scoop" / "apps" / "driftwatch" / "current" / du.INTERNAL).mkdir(parents=True)
        with self.frozen(d / "scoop" / "apps" / "driftwatch" / "current" / du.EXE):
            self.assertEqual(du.layout().kind, "scoop")
        with self.frozen(d / "one" / du.EXE, platform="darwin"):
            self.assertEqual(du.layout().kind, "other")
        self.assertFalse(du.can_install(du.Layout("scoop")))
        self.assertTrue(du.can_install(du.Layout("folder")))


class OneFileTest(unittest.TestCase):
    """Driftwatch.exe on its own: downloaded beside it, checked, renamed into place."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.exe = self.d / du.EXE
        self.exe.write_bytes(b"old program")
        self.lay = du.Layout("onefile", self.exe, self.d)
        p = mock.patch.object(du, "file_version", lambda path: (9, 9, 9))  # what a_release says
        p.start()
        self.addCleanup(p.stop)

    def test_swaps_in_a_checked_download(self):
        rel, gh = a_release({du.EXE: b"new program"})
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "signer", lambda p: ME), \
                mock.patch.object(du, "ulog", lambda t: None):
            out, old = du.install_onefile(rel, self.lay)
        self.assertEqual(out, self.exe)
        self.assertEqual(old, self.d / (du.EXE + ".old"))
        self.assertEqual(self.exe.read_bytes(), b"new program")
        self.assertEqual((self.d / (du.EXE + ".old")).read_bytes(), b"old program")
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), [du.EXE, du.EXE + ".old"])
        # the next start (the new version) removes the old one
        du.cleanup(self.lay)
        self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE])

    def test_another_publisher_isnt_installed(self):
        rel, gh = a_release({du.EXE: b"someone else's program"})
        other = du.Signer("CN=Someone Else", ME.root)
        with mock.patch.object(du, "_open", gh), \
                mock.patch.object(du, "signer", lambda p: ME if Path(p) == self.exe else other), \
                self.assertRaises(du.UpdateError) as e:
            du.install_onefile(rel, self.lay)
        self.assertIn("not by the publisher", str(e.exception))
        self.assertEqual(self.exe.read_bytes(), b"old program")
        self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE], "the download is deleted")

    def test_an_unsigned_download_isnt_installed(self):
        rel, gh = a_release({du.EXE: b"new program"})
        with mock.patch.object(du, "_open", gh), \
                mock.patch.object(du, "signer", lambda p: ME if Path(p) == self.exe else None), \
                self.assertRaises(du.UpdateError):
            du.install_onefile(rel, self.lay)
        self.assertEqual(self.exe.read_bytes(), b"old program")
        self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE])

    def test_an_unsigned_copy_downloads_nothing(self):
        rel, gh = a_release({du.EXE: b"new program"})
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "signer", lambda p: None), \
                self.assertRaises(du.UpdateError) as e:
            du.install_onefile(rel, self.lay)
        self.assertIn("isn't signed", str(e.exception))
        self.assertEqual(gh.asked, [])

    def test_an_older_signed_program_isnt_installed(self):
        """A release whose Driftwatch.exe is an older signed one (the hashes in SHA256SUMS.txt match it): its version
        resource gives it away."""
        rel, gh = a_release({du.EXE: b"an older signed program"})
        for fv in ((1, 3, 2), None):
            with mock.patch.object(du, "_open", gh), mock.patch.object(du, "signer", lambda p: ME), \
                    mock.patch.object(du, "file_version", lambda p: fv), self.assertRaises(du.UpdateError) as e:
                du.install_onefile(rel, self.lay)
            self.assertIn("not 9.9.9 as the release says", str(e.exception))
            self.assertEqual(self.exe.read_bytes(), b"old program")
            self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE], "the download is deleted")

    def test_a_new_program_that_wont_start_is_swapped_back(self):
        rel, gh = a_release({du.EXE: b"new program"})
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "signer", lambda p: ME), \
                mock.patch.object(du, "ulog", lambda t: None):
            exe, old = du.install_onefile(rel, self.lay)
            du.undo_onefile(exe, old)
        self.assertEqual(self.exe.read_bytes(), b"old program")
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), [du.EXE, du.EXE + ".failed"])
        du.cleanup(self.lay)  # the failed one goes at the next start, like .old
        self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE])

    def test_a_new_program_thats_already_gone_is_swapped_back(self):
        """An antivirus that quarantined the new Driftwatch.exe (why it wouldn't start) leaves nothing to move aside:
        the old one still goes back (second outside review, 1.4.1)."""
        rel, gh = a_release({du.EXE: b"new program"})
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "signer", lambda p: ME), \
                mock.patch.object(du, "ulog", lambda t: None):
            exe, old = du.install_onefile(rel, self.lay)
            exe.unlink()  # quarantined
            du.undo_onefile(exe, old)
        self.assertEqual(self.exe.read_bytes(), b"old program")
        self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE])

    def test_a_tampered_download_isnt_installed(self):
        rel, gh = a_release({du.EXE: b"new program"})
        gh.files[DL + du.EXE] = b"new progrAm"  # same size, different bytes
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "signer", lambda p: ME), \
                self.assertRaises(du.UpdateError):
            du.install_onefile(rel, self.lay)
        self.assertEqual(self.exe.read_bytes(), b"old program")
        self.assertEqual([p.name for p in self.d.iterdir()], [du.EXE])


def zip_of(files: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


def listed(files: dict) -> str:
    """What the build writes into the folder build's exe for these zip entries: the same formula as folder_digest,
    written out again here so a change to it shows."""
    lines = sorted(f"{name[len('Driftwatch/'):]}\t{hashlib.sha256(data).hexdigest()}\n" for name, data in files.items()
                   if name != "Driftwatch/" + du.EXE)
    return hashlib.sha256("".join(lines).encode()).hexdigest()


class DigestTest(unittest.TestCase):
    def test_folder_digest(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        files = {"Driftwatch/Driftwatch.exe": b"program", "Driftwatch/_internal/python3.dll": b"dll",
                 "Driftwatch/_internal/tcl/init.tcl": b"tcl", "Driftwatch/README.md": b"readme"}
        for name, data in files.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_bytes(data)
        app = d / "Driftwatch"
        self.assertEqual(du.folder_digest(app), listed(files))
        (app / du.EXE).write_bytes(b"signed now")  # signing the exe doesn't change it
        self.assertEqual(du.folder_digest(app), listed(files))
        for change in (lambda: (app / "_internal/tcl/init.tcl").write_bytes(b"exec evil"),
                       lambda: (app / "_internal/extra.dll").write_bytes(b"x"),
                       lambda: (app / "README.md").unlink()):
            change()
            self.assertNotEqual(du.folder_digest(app), listed(files))


class FolderTest(unittest.TestCase):
    """The zip's folder build: unpacked and checked in %TEMP%, then swapped in by the new copy."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.tmp = self.d / "temp"
        self.tmp.mkdir()
        p = mock.patch.object(du.tempfile, "tempdir", str(self.tmp))
        p.start()
        self.addCleanup(p.stop)
        self.app = self.d / "Driftwatch"
        (self.app / du.INTERNAL).mkdir(parents=True)
        (self.app / du.EXE).write_bytes(b"old program")
        (self.app / du.INTERNAL / "python3.dll").write_bytes(b"old dll")
        (self.app / "README.md").write_text("old readme")
        (self.app / "my notes.txt").write_text("mine")      # the person's own files stay
        (self.app / "my notes.txt.old").write_text("mine too")
        self.lay = du.Layout("folder", self.app / du.EXE, self.app)
        self.new = {"Driftwatch/Driftwatch.exe": b"new program", "Driftwatch/_internal/python3.dll": b"new dll",
                    "Driftwatch/_internal/base_library.zip": b"lib", "Driftwatch/README.md": b"new readme"}
        for p in (mock.patch.object(du, "signer", lambda p: ME), mock.patch.object(du, "ulog", lambda t: None),
                  mock.patch.object(du, "file_version", lambda path: (9, 9, 9)),
                  mock.patch.object(du, "file_string", lambda path, key: listed(self.new) if key == du.FILES_KEY
                                    else None)):
            p.start()
            self.addCleanup(p.stop)

    def test_stage_then_finish(self):
        rel, gh = a_release({du.ZIP: zip_of(self.new)})
        with mock.patch.object(du, "_open", gh):
            staged = du.stage_folder(rel, self.lay)
        self.assertEqual(staged.read_bytes(), b"new program")
        self.assertIn(self.tmp, staged.parents)
        self.assertEqual((self.app / du.EXE).read_bytes(), b"old program", "nothing changes until this copy closes")
        # the staged copy, started with --finish-update once this one has closed
        with mock.patch.object(du.sys, "executable", str(staged)), \
                mock.patch.object(du, "wait_for_exit", lambda pid, timeout=90: True):
            self.assertEqual(du.finish_update(self.app, 12345, restart=False), 0)
        self.assertEqual((self.app / du.EXE).read_bytes(), b"new program")
        self.assertEqual((self.app / du.INTERNAL / "base_library.zip").read_bytes(), b"lib")
        self.assertEqual((self.app / "README.md").read_text(), "new readme")
        self.assertEqual((self.app / "my notes.txt").read_text(), "mine")
        self.assertTrue((self.app / (du.EXE + ".old")).exists())
        # the updated program's first start (--updated) removes the old version, and only that
        du.cleanup(self.lay, after_update=True)
        self.assertEqual(sorted(p.name for p in self.app.iterdir()),
                         sorted([du.EXE, du.INTERNAL, "README.md", "my notes.txt", "my notes.txt.old"]))
        self.assertEqual(list(self.tmp.iterdir()), [], "the staging folder goes too")

    def test_a_failed_swap_puts_the_old_version_back(self):
        staged = self.d / "staged"
        (staged / du.INTERNAL).mkdir(parents=True)
        (staged / du.EXE).write_bytes(b"new program")
        (staged / du.INTERNAL / "python3.dll").write_bytes(b"new dll")
        real = shutil.copytree

        def broken(src, dst, *a, **k):
            real(src, dst, *a, **k)
            raise OSError("disk full")
        with mock.patch.object(du.shutil, "copytree", broken), self.assertRaises(OSError):
            du.swap_in(self.app, staged)
        self.assertEqual((self.app / du.EXE).read_bytes(), b"old program")
        self.assertEqual((self.app / du.INTERNAL / "python3.dll").read_bytes(), b"old dll")
        self.assertFalse(any(p.name.endswith(".old") and p.name != "my notes.txt.old" for p in self.app.iterdir()))

    def test_finish_refuses_a_folder_that_isnt_driftwatch(self):
        other = self.d / "elsewhere"
        other.mkdir()
        with mock.patch.object(du, "wait_for_exit", lambda pid, timeout=90: True):
            self.assertEqual(du.finish_update(other, 1, restart=False), 1)
        self.assertEqual(list(other.iterdir()), [])

    def test_unsafe_zips_arent_unpacked(self):
        for files in ({"Driftwatch/../../evil.exe": b"x"}, {"elsewhere/Driftwatch.exe": b"x"},
                      {"/abs/Driftwatch.exe": b"x"}, {"Driftwatch/Driftwatch.exe": b"x", "README.md": b"x"}):
            rel, gh = a_release({du.ZIP: zip_of(files)})
            with mock.patch.object(du, "_open", gh), self.assertRaises(du.UpdateError, msg=files):
                du.stage_folder(rel, self.lay)
        self.assertFalse((self.d / "evil.exe").exists())

    def test_a_zip_without_the_program_isnt_installed(self):
        rel, gh = a_release({du.ZIP: zip_of({"Driftwatch/README.md": b"x"})})
        with mock.patch.object(du, "_open", gh), self.assertRaises(du.UpdateError):
            du.stage_folder(rel, self.lay)

    def test_an_older_signed_build_isnt_staged(self):
        rel, gh = a_release({du.ZIP: zip_of(self.new)})
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "file_version", lambda p: (1, 3, 2)), \
                self.assertRaises(du.UpdateError) as e:
            du.stage_folder(rel, self.lay)
        self.assertIn("not 9.9.9", str(e.exception))

    def test_files_the_exe_doesnt_list_arent_staged(self):
        """The signed exe lists the files that come with it: a changed DLL, an added file, or no list, and the zip
        isn't installed (outside review, 1.4.1)."""
        changed = dict(self.new, **{"Driftwatch/_internal/python3.dll": b"evil dll"})
        added = dict(self.new, **{"Driftwatch/_internal/version.dll": b"evil dll"})
        for files, want in ((changed, "aren't the ones"), (added, "aren't the ones")):
            rel, gh = a_release({du.ZIP: zip_of(files)})
            with mock.patch.object(du, "_open", gh), self.assertRaises(du.UpdateError) as e:
                du.stage_folder(rel, self.lay)
            self.assertIn(want, str(e.exception))
        rel, gh = a_release({du.ZIP: zip_of(self.new)})
        with mock.patch.object(du, "_open", gh), mock.patch.object(du, "file_string", lambda p, k: None), \
                self.assertRaises(du.UpdateError) as e:
            du.stage_folder(rel, self.lay)
        self.assertIn("doesn't list the files", str(e.exception))
        self.assertEqual(list(self.tmp.iterdir()), [])
        self.assertEqual((self.app / du.INTERNAL / "python3.dll").read_bytes(), b"old dll")

    def test_a_failed_stage_leaves_nothing_in_temp(self):
        """Every way staging can fail removes what it unpacked (outside review, 1.4.1)."""
        good = zip_of(self.new)
        cases = [({du.ZIP: zip_of({"Driftwatch/../../evil.exe": b"x"})}, {}),  # unsafe zip
                 ({du.ZIP: zip_of({"Driftwatch/README.md": b"x"})}, {}),       # no program
                 ({du.ZIP: good}, {"file_version": lambda p: (1, 3, 2)}),       # wrong version
                 ({du.ZIP: good}, {"file_string": lambda p, k: "0" * 64}),      # files it doesn't list
                 ({du.ZIP: good}, {"signer": lambda p: ME if Path(p) == self.lay.exe else None})]  # unsigned
        for files, patches in cases:
            rel, gh = a_release(files)
            with mock.patch.object(du, "_open", gh), mock.patch.multiple(du, **patches) if patches else \
                    mock.patch.object(du, "ulog", lambda t: None), self.assertRaises(du.UpdateError, msg=patches):
                du.stage_folder(rel, self.lay)
            self.assertEqual(list(self.tmp.iterdir()), [], f"left behind: {patches or files}")


@unittest.skipUnless(sys.platform == "win32", "Authenticode is checked by Windows")
class SignatureTest(unittest.TestCase):
    """signer() against real files: Python's own python.exe is signed by the Python Software Foundation."""

    def test_signed_unsigned_and_tampered(self):
        exe = Path(sys.executable)
        got = du.signer(exe)
        if got is None and not os.environ.get("GITHUB_ACTIONS"):
            self.skipTest(f"{exe} isn't signed here")
        self.assertIsNotNone(got, f"{exe} should be signed by the PSF")
        self.assertIn("Python Software Foundation", got.subject)
        self.assertTrue(got.root)
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        copy = d / "python-copy.exe"
        shutil.copyfile(exe, copy)
        self.assertEqual(du.signer(copy), got, "a byte-for-byte copy is signed the same")
        data = bytearray(copy.read_bytes())
        data[len(data) // 3] ^= 0xFF
        bad = d / "tampered.exe"
        bad.write_bytes(bytes(data))
        self.assertIsNone(du.signer(bad), "a changed byte breaks the signature")
        plain = d / "plain.exe"
        plain.write_bytes(b"MZ not really a program")
        self.assertIsNone(du.signer(plain))
        self.assertIsNone(du.signer(d / "missing.exe"))

    def test_file_version(self):
        """python.exe's version resource starts with Python's own version, and names Python."""
        fv = du.file_version(sys.executable)
        if fv is None and not os.environ.get("GITHUB_ACTIONS"):
            self.skipTest(f"{sys.executable} has no version resource here")
        self.assertEqual(fv[:2], sys.version_info[:2])
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        plain = d / "plain.exe"
        plain.write_bytes(b"MZ not really a program")
        self.assertIsNone(du.file_version(plain))
        self.assertIsNone(du.file_version(d / "missing.exe"))
        self.assertIn("Python", du.file_string(sys.executable, "ProductName"))
        self.assertIsNone(du.file_string(sys.executable, du.FILES_KEY))
        self.assertIsNone(du.file_string(plain, "ProductName"))


if __name__ == "__main__":
    unittest.main()
