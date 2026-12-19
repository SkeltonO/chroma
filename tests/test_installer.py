import os
import shutil
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

ARCH = "MacOS" if sys.platform == "darwin" else "Linux-x86-64"
REPO = Path(__file__).resolve().parent.parent


@unittest.skipUnless(os.name == "posix", "the shell installer runs on macOS and Linux")
class TestShellInstaller(unittest.TestCase):
    """The installer is what users actually run, so drive it in a sandbox."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.ofx = base / "ofx"
        self.lut = base / "lut"
        self.data = base / "data"
        for path in (self.home, self.ofx, self.lut, self.data):
            path.mkdir()

        root = base / "release"
        (root / "dctl").mkdir(parents=True)
        (root / "docs").mkdir()
        bundle = root / "FilmLab.ofx.bundle" / "Contents" / ARCH
        bundle.mkdir(parents=True)
        (bundle / "FilmLab.ofx").write_bytes(b"film-lab-binary")
        (root / "FilmLab.ofx.bundle" / "Contents" / "Info.plist").write_text("<plist/>")
        (root / "dctl" / "portra400.dctl").write_text("// FilmLab 9.9.9 portra\n")
        (root / "dctl" / "gold200.dctl").write_text("// FilmLab 9.9.9 gold\n")
        (root / "docs" / "FilmLab-Guide.pdf").write_bytes(b"%PDF-1.4\n")
        (root / "README.md").write_text("readme\n")
        (root / "LICENSE").write_text("licence\n")
        (root / "NOTICE").write_text("notice\n")
        shutil.copy(REPO / "install.sh", root / "install.sh")
        self.root = root

        self.env = dict(os.environ)
        self.env.update({
            "HOME": str(self.home),
            "FILMLAB_OFX_DIR": str(self.ofx),
            "FILMLAB_LUT_DIR": str(self.lut),
            "FILMLAB_DATA_DIR": str(self.data),
        })

    def run_installer(self, *flags):
        return subprocess.run(["sh", str(self.root / "install.sh"), *flags],
                              env=self.env, capture_output=True, text=True)

    def test_installs_every_file_and_verifies_it(self):
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2/2 DCTLs match this release", result.stdout)
        self.assertIn("OpenFX bundle and binary are in place", result.stdout)

        self.assertEqual((self.lut / "portra400.dctl").read_text(),
                         (self.root / "dctl" / "portra400.dctl").read_text())
        self.assertEqual((self.lut / "gold200.dctl").read_text(),
                         (self.root / "dctl" / "gold200.dctl").read_text())
        binary = self.ofx / "FilmLab.ofx.bundle" / "Contents" / ARCH / "FilmLab.ofx"
        self.assertEqual(binary.read_bytes(), b"film-lab-binary")
        for name in ("FilmLab-Guide.pdf", "README.md", "LICENSE", "NOTICE"):
            self.assertTrue((self.data / name).is_file(), name)

    def test_companions_and_custom_presets(self):
        for rel in ("Tools/filmlab/cli.py", "Tools/presets/example.json", "Tools/Panel.command", "ofx/LICENSE.md"):
            src = self.root / rel
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_text(rel)
        self.assertEqual(self.run_installer("--user").returncode, 0)
        tools = self.data / "Tools"
        self.assertEqual((self.data / "OpenFX-LICENSE.md").read_text(), "ofx/LICENSE.md")
        self.assertEqual((tools / "Panel.command").read_text(), "Tools/Panel.command")
        preset = tools / "presets/example.json"
        preset.write_text("custom")
        self.assertEqual(self.run_installer("--user").returncode, 0)
        self.assertEqual(preset.read_text(), "custom")
        self.assertEqual(self.run_installer("--user", "--uninstall").returncode, 0)
        self.assertEqual(preset.read_text(), "custom")
        self.assertFalse((tools / "filmlab/cli.py").exists())
        self.assertFalse((self.data / "OpenFX-LICENSE.md").exists())

    def test_companions_refuse_linked_destination(self):
        (self.root / "Tools").mkdir()
        (self.root / "Tools/Panel.command").write_text("launcher")
        (self.data / "Tools").symlink_to(self.home)
        self.assertNotEqual(self.run_installer().returncode, 0)
        self.assertFalse((self.home / "Panel.command").exists())
        self.assertEqual(list(self.lut.iterdir()), [])

    def test_replacing_a_bundle_keeps_a_backup(self):
        old = self.ofx / "FilmLab.ofx.bundle" / "Contents" / "old.txt"
        old.parent.mkdir(parents=True)
        old.write_text("previous install\n")
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        backups = list((self.data / "Backups").glob("FilmLab.ofx.bundle-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "Contents" / "old.txt").read_text(),
                         "previous install\n")
        self.assertFalse((self.ofx / "FilmLab.ofx.bundle" / "Contents" / "old.txt").exists())

    def test_user_mode_installs_dctls_without_the_plugin(self):
        result = self.run_installer("--user")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OpenFX     skipped", result.stdout)
        self.assertTrue((self.lut / "portra400.dctl").is_file())
        self.assertEqual(list(self.ofx.iterdir()), [])

    def test_dry_run_changes_nothing(self):
        result = self.run_installer("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("(dry run - nothing is written)", result.stdout)
        self.assertEqual(list(self.lut.iterdir()), [])
        self.assertEqual(list(self.ofx.iterdir()), [])
        self.assertEqual(list(self.data.iterdir()), [])

    def test_uninstall_removes_installed_files_and_keeps_edited_ones(self):
        self.assertEqual(self.run_installer().returncode, 0)
        edited = self.lut / "portra400.dctl"
        edited.write_text(edited.read_text() + "// mine\n")
        result = self.run_installer("--uninstall")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Left modified DCTL in place", result.stdout)
        self.assertIn("removed 1 from", result.stdout)
        self.assertTrue(edited.is_file())
        self.assertFalse((self.lut / "gold200.dctl").exists())
        self.assertFalse((self.ofx / "FilmLab.ofx.bundle").exists())
        self.assertFalse((self.data / "FilmLab-Guide.pdf").exists())

    def test_rejects_missing_binary_before_changing_files(self):
        (self.root / "FilmLab.ofx.bundle" / "Contents" / ARCH / "FilmLab.ofx").unlink()
        old = self.ofx / "FilmLab.ofx.bundle"
        old.mkdir()
        (old / "keep").touch()
        self.assertEqual(self.run_installer().returncode, 2)
        self.assertTrue((old / "keep").is_file())
        self.assertEqual(list(self.lut.iterdir()), [])

    def test_guide_does_not_follow_destination_symlink(self):
        other = self.home / "other"
        other.write_text("keep")
        (self.data / "FilmLab-Guide.pdf").symlink_to(other)
        self.assertEqual(self.run_installer("--user").returncode, 0)
        self.assertEqual(other.read_text(), "keep")

    def test_help_exits_cleanly(self):
        result = self.run_installer("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("./install.sh --uninstall", result.stdout)

    def test_missing_lut_folder_explains_itself(self):
        self.env["FILMLAB_LUT_DIR"] = str(Path(self.tmp.name) / "absent")
        result = self.run_installer()
        self.assertEqual(result.returncode, 2)
        self.assertIn("LUT folder was not found", result.stderr)
        self.assertIn("FILMLAB_LUT_DIR", result.stderr)


class TestWindowsInstaller(unittest.TestCase):
    def test_windows_scripts_ship_beside_the_shell_installer(self):
        ps1 = (REPO / "install.ps1").read_text()
        cmd = (REPO / "install.cmd").read_text()
        self.assertIn("param(", ps1)
        self.assertIn("-Uninstall", ps1)
        self.assertIn("-DryRun", ps1)
        self.assertIn("$env:ProgramFiles", ps1)
        self.assertIn("Common Files\\OFX\\Plugins", ps1)
        self.assertIn("install.ps1", cmd)

    def test_packaging_ships_every_installer_in_every_archive(self):
        source = (REPO / "tools" / "package_release.py").read_text()
        for name in ("install.sh", "install.ps1", "install.cmd"):
            self.assertIn(f"Path('{name}')", source)
        self.assertNotIn("if folder == 'ofx':", source)


if __name__ == "__main__":
    unittest.main()
