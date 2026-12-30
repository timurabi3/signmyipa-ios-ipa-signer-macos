"""Integration tests on macOS, with a fixture download and no app launches."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = "SignMyIPA.app"
PROGRAM = "Contents/MacOS/SignMyIPA"


@unittest.skipUnless(sys.platform == "darwin", "requires native macOS tools")
class InstallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.archive = Path(directory.name) / "download.zip"
        subprocess.run(
            [sys.executable, ROOT / "scripts/package.py", cls.archive], check=True
        )

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.destination = self.root / "Test Apps"
        self.destination.mkdir()
        self.app = self.destination / APP
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.shim(
            "curl",
            """
            echo called > "$HOME/transport"
            if [[ "$MODE" = interrupted ]]; then exit 28; fi
            while [[ "$1" != -o ]]; do shift; done
            cp "$ARCHIVE" "$2"
            if [[ "$MODE" = corrupt ]]; then printf x >> "$2"; fi
            if [[ "$MODE" = changed ]]; then touch "$INSTALL_DIR/SignMyIPA.app/changed"; fi
            if [[ "$MODE" = late ]]; then mkdir "$INSTALL_DIR/SignMyIPA.app"; fi
        """,
        )
        self.shim("open", 'touch "$HOME/launch"; exit 91')
        self.shim("xattr", 'touch "$HOME/metadata"; exit 92')
        self.shim("pgrep", 'if [[ "$MODE" = running ]]; then exit 0; fi; exit 1')
        self.shim(
            "codesign",
            """
            echo "${!#}" >> "$HOME/verified"
            if [[ "$MODE" = invalid ]]; then exit 9; fi
            if [[ "$MODE" = signal && "${!#}" = "$INSTALL_DIR/SignMyIPA.app" ]]; then kill -TERM "$PPID"; fi
            if [[ "$MODE" = fail-installed && "${!#}" = "$INSTALL_DIR/SignMyIPA.app" ]]; then exit 10; fi
            exec /usr/bin/codesign "$@"
        """,
        )

    def shim(self, name, commands):
        executable = self.bin / name
        executable.write_text("#!/bin/bash\nset -eu\n" + commands + "\n")
        executable.chmod(0o700)

    def run_install(self, mode="", success=False):
        log = self.root / "verified"
        log.unlink(missing_ok=True)
        result = subprocess.run(
            ["/bin/bash"],
            input=(ROOT / "install.sh").read_bytes(),
            cwd=self.root,
            capture_output=True,
            timeout=100,
            env=dict(
                HOME=str(self.root),
                TMPDIR=str(self.root) + "/",
                PATH=str(self.bin) + ":/usr/bin:/bin",
                MODE=mode,
                INSTALL_DIR=str(self.destination),
                NO_OPEN="1",
                ARCHIVE=str(self.archive),
            ),
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        verified = log.read_text().splitlines() if log.exists() else []
        if mode in {"running", "interrupted", "corrupt", "busy"}:
            self.assertEqual([], verified)
        if mode in {"fail-installed", "signal"} or success:
            self.assertEqual(2, len(verified))
            self.assertEqual(str(self.app), verified[-1])
        if mode == "signal":
            self.assertEqual(130, result.returncode)
        if mode == "corrupt":
            self.assertIn(b"checksum mismatch", result.stderr)
        if mode == "interrupted":
            self.assertEqual(28, result.returncode)
        self.assertFalse((self.root / "launch").exists())
        self.assertFalse((self.root / "metadata").exists())
        self.assertFalse(list(self.destination.glob(".SignMyIPA.stage.*")))
        if mode != "busy":
            self.assertFalse((self.destination / ".SignMyIPA.installing").exists())

    def prior(self):
        shutil.copytree(ROOT / APP, self.app)
        shutil.copyfile(
            ROOT / "assets/AppIcon.icns", self.app / "Contents/Resources/AppIcon.icns"
        )
        return self.app.stat().st_ino

    def test_clean_install_and_repeat(self):
        self.run_install(success=True)
        subprocess.run(
            ["/usr/bin/codesign", "--verify", "--deep", "--strict", self.app],
            check=True,
        )
        inode = self.app.stat().st_ino
        self.run_install(success=True)
        self.assertEqual(inode, self.app.stat().st_ino)
        self.assertEqual([self.app], list(self.destination.iterdir()))

    def test_upgrade_retains_old_package(self):
        inode = self.prior()
        self.run_install(success=True)
        backups = list(self.destination.glob(".SignMyIPA.backup.*/SignMyIPA.app"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(inode, backups[0].stat().st_ino)
        self.assertFalse((self.app / "Contents/Resources/AppIcon.icns").exists())

    def test_unrelated_destination(self):
        self.app.mkdir()
        marker = self.app / "unrelated"
        marker.touch()
        self.run_install()
        self.assertTrue(marker.exists())

    def test_unknown_build(self):
        self.prior()
        (self.app / PROGRAM).write_bytes(b"other version")
        self.run_install()
        self.assertEqual((self.app / PROGRAM).read_bytes(), b"other version")

    def test_directory_link(self):
        self.app.symlink_to(self.bin)
        self.run_install()
        self.assertTrue(self.app.is_symlink())

    def test_link_inside_bundle(self):
        self.prior()
        original = self.app / PROGRAM
        original.unlink()
        original.symlink_to(ROOT / APP / PROGRAM)
        self.run_install()
        self.assertTrue(original.is_symlink())

    def test_failure_retains_prior_copy(self):
        inode = self.prior()
        for mode in (
            "interrupted",
            "corrupt",
            "invalid",
            "running",
            "fail-installed",
            "changed",
        ):
            with self.subTest(mode=mode):
                self.run_install(mode)
                self.assertEqual(self.app.stat().st_ino, inode)
                self.assertTrue(
                    (self.app / "Contents/Resources/AppIcon.icns").is_file()
                )
                self.assertEqual([self.app], list(self.destination.iterdir()))

    def test_changed_during_transfer(self):
        self.run_install("late")
        self.assertTrue(self.app.is_dir())
        self.assertEqual([], list(self.app.iterdir()))

    def test_signal_during_replacement(self):
        inode = self.prior()
        self.run_install("signal")
        self.assertEqual(self.app.stat().st_ino, inode)
        self.assertEqual([self.app], list(self.destination.iterdir()))

    def test_modified_icon(self):
        self.prior()
        icon = self.app / "Contents/Resources/AppIcon.icns"
        icon.write_bytes(b"personal copy")
        self.run_install()
        self.assertEqual(icon.read_bytes(), b"personal copy")

    def test_preexisting_file(self):
        self.app.write_bytes(b"user file")
        self.run_install()
        self.assertEqual(self.app.read_bytes(), b"user file")

    def test_existing_lock(self):
        lock = self.destination / ".SignMyIPA.installing"
        lock.mkdir()
        self.run_install("busy")
        self.assertTrue(lock.is_dir())
        self.assertFalse((self.root / "transport").exists())

    def test_rejected_new_install(self):
        self.run_install("fail-installed")
        self.assertEqual([], list(self.destination.iterdir()))


if __name__ == "__main__":
    unittest.main()
