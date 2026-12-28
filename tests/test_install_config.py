import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import install


FIXTURES = Path(__file__).parent / "fixtures"
APP_URL = (
    "https://storage.googleapis.com/antigravity-public/antigravity-hub/"
    "2.8.0-5810824271495168/linux-x64/Antigravity.tar.gz"
)
IDE_URL = (
    "https://edgedl.me.gvt1.com/edgedl/release2/j0qc3/antigravity/stable/"
    "2.5.2-6697361355964416/linux-x64/Antigravity%20IDE.tar.gz"
)


def download_page() -> str:
    return (FIXTURES / "download_page.html").read_text()


class DownloadProgressTest(unittest.TestCase):
    def run_download(self, data, headers):
        response = io.BytesIO(data)
        response.headers = headers
        progress = Mock()
        with TemporaryDirectory() as tmp, patch.object(install.urllib.request, "urlopen", return_value=response):
            dest = Path(tmp) / "archive.tar.gz"
            install.download(APP_URL, dest, progress)
            self.assertEqual(dest.read_bytes(), data)
        return progress

    def test_download_reports_initial_and_final_bytes(self):
        data = b"x" * 300000
        progress = self.run_download(data, {"Content-Length": str(len(data))})
        self.assertEqual(progress.call_args_list[0].args, (0, len(data)))
        self.assertEqual(progress.call_args_list[-1].args, (len(data), len(data)))

    def test_missing_or_invalid_length_is_unknown(self):
        for headers in ({}, {"Content-Length": "invalid"}, {"Content-Length": "-1"}):
            with self.subTest(headers=headers):
                progress = self.run_download(b"abc", headers)
                self.assertEqual(progress.call_args.args, (3, 0))

    def test_truncated_download_fails(self):
        response = io.BytesIO(b"abc")
        response.headers = {"Content-Length": "10"}
        with TemporaryDirectory() as tmp, patch.object(install.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(OSError, "Incomplete download"):
                install.download(APP_URL, Path(tmp) / "archive", Mock())

    def test_progress_protocol_is_opt_in_and_flushed(self):
        with patch("builtins.print") as output:
            install.emit_progress(False, "app", "extract")
            output.assert_not_called()
            install.emit_progress(True, "app", "download", received=1, total=2)
            line = output.call_args.args[0]
            self.assertTrue(line.startswith(install.PROGRESS_PREFIX))
            self.assertEqual(install.json.loads(line[len(install.PROGRESS_PREFIX):]),
                             dict(product="app", phase="download", received=1, total=2))
            self.assertTrue(output.call_args.kwargs["flush"])


class ProductConfigTest(unittest.TestCase):
    def test_app_product_does_not_define_restart_helper(self):
        self.assertNotIn("restart_command", install.PRODUCTS["app"])

    def test_every_product_defines_a_url_override_env(self):
        for product, cfg in install.PRODUCTS.items():
            with self.subTest(product=product):
                self.assertIn("url_override_env", cfg)

    def test_removes_legacy_restart_helper(self):
        with TemporaryDirectory() as tmp:
            restart_helper = Path(tmp) / "antigravity-restart"
            restart_helper.write_text("#!/bin/sh\n")

            install.remove_legacy_restart_helper(restart_helper)

            self.assertFalse(restart_helper.exists())


class FindLauncherTest(unittest.TestCase):
    """The app executable was renamed in 2.42.0; both layouts must install."""

    def find(self, product, *names):
        with TemporaryDirectory() as tmp:
            extracted = Path(tmp)
            for name in names:
                (extracted / name).write_text("")
            return install.find_launcher(extracted, install.PRODUCTS[product])

    def test_app_finds_the_executable_renamed_in_2_42(self):
        self.assertEqual(self.find("app", "antigravity-app", "chrome-sandbox"), "antigravity-app")

    def test_app_still_finds_the_pre_2_42_executable(self):
        self.assertEqual(self.find("app", "antigravity", "chrome-sandbox"), "antigravity")

    def test_app_prefers_the_new_name_when_both_exist(self):
        self.assertEqual(self.find("app", "antigravity", "antigravity-app"), "antigravity-app")

    def test_ide_finds_its_executable(self):
        self.assertEqual(self.find("ide", "antigravity-ide"), "antigravity-ide")

    def test_missing_launcher_names_expected_and_found_files(self):
        with self.assertRaises(SystemExit) as raised:
            self.find("app", "antigravity-renamed-again")
        message = str(raised.exception)
        self.assertIn("antigravity-app", message)
        self.assertIn("antigravity-renamed-again", message)


class StartupWMClassTest(unittest.TestCase):
    """2.42.0+ reports WM_CLASS=antigravity-app under X11/XWayland."""

    def test_app_uses_antigravity_app_wm_class_for_renamed_executable(self):
        self.assertEqual(
            install.startup_wm_class_for(install.PRODUCTS["app"], "antigravity-app"),
            "antigravity-app",
        )

    def test_app_keeps_legacy_wm_class_for_pre_2_42_executable(self):
        self.assertEqual(
            install.startup_wm_class_for(install.PRODUCTS["app"], "antigravity"),
            "Antigravity",
        )

    def test_ide_keeps_its_default_wm_class(self):
        self.assertEqual(
            install.startup_wm_class_for(install.PRODUCTS["ide"], "antigravity-ide"),
            "Antigravity IDE",
        )


class ParseDownloadPageTest(unittest.TestCase):
    """The download page is plain HTML since the site moved to Astro."""

    def setUp(self):
        self.page = download_page()

    def test_parses_app_linux_x64_download(self):
        version, url = install.parse_download(self.page, "app")

        self.assertEqual(version, "2.8.0")
        self.assertEqual(url, APP_URL)

    def test_parses_ide_linux_x64_download(self):
        version, url = install.parse_download(self.page, "ide")

        self.assertEqual(version, "2.5.2")
        self.assertEqual(url, IDE_URL)

    def test_ignores_arm_builds(self):
        for product in install.PRODUCTS:
            with self.subTest(product=product):
                _, url = install.parse_download(self.page, product)

                self.assertNotIn("linux-arm", url)

    def test_unescapes_html_entities_in_href(self):
        page = f'<a href="{APP_URL}?a=1&amp;b=2">x64</a>'

        _, url = install.parse_download(page, "app")

        self.assertEqual(url, f"{APP_URL}?a=1&b=2")

    def test_missing_link_reports_the_override_env(self):
        with self.assertRaises(SystemExit) as raised:
            install.parse_download("<html></html>", "ide")

        self.assertIn("ANTIGRAVITY_IDE_URL", str(raised.exception))


class UrlOverrideTest(unittest.TestCase):
    def test_ide_url_override_takes_precedence(self):
        with patch.dict("os.environ", {"ANTIGRAVITY_IDE_URL": IDE_URL}):
            version, url = install.parse_download(download_page(), "ide")

        self.assertEqual(version, "2.5.2")
        self.assertEqual(url, IDE_URL)

    def test_app_url_override_takes_precedence(self):
        with patch.dict("os.environ", {"ANTIGRAVITY_APP_URL": APP_URL}):
            version, url = install.parse_download(download_page(), "app")

        self.assertEqual(version, "2.8.0")
        self.assertEqual(url, APP_URL)

    def test_override_works_without_a_download_page(self):
        """The escape hatch must survive the page becoming unparseable."""
        with patch.dict("os.environ", {"ANTIGRAVITY_IDE_URL": IDE_URL}):
            version, url = install.parse_download("", "ide")

        self.assertEqual(version, "2.5.2")
        self.assertEqual(url, IDE_URL)

    def test_override_rejects_a_url_for_the_wrong_product(self):
        with patch.dict("os.environ", {"ANTIGRAVITY_IDE_URL": APP_URL}):
            with self.assertRaises(SystemExit):
                install.override_url("ide")

    def test_no_override_returns_none(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(install.override_url("ide"))


@contextlib.contextmanager
def fake_install_root(product, version, alt_version=None):
    """Point a product's install roots at temp dirs holding version markers.

    ALT_OPT is redirected too, so the real /opt on the developer's machine can
    never leak into a test result.
    """
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        root = tmp / "primary" / install.PRODUCTS[product]["install_root"].name
        alt_opt = tmp / "alt"
        alt = alt_opt / root.name
        for target, value in ((root, version), (alt, alt_version)):
            if value is not None:
                target.mkdir(parents=True)
                (target / install.VERSION_MARKER).write_text(value + "\n")
        with patch.dict(install.PRODUCTS[product], {"install_root": root}):
            with patch.object(install, "ALT_OPT", alt_opt):
                yield root, alt


class InstalledVersionTest(unittest.TestCase):
    def test_reads_and_strips_the_version_marker(self):
        with fake_install_root("ide", "2.5.2") as (root, _):
            self.assertEqual(install.installed_version("ide"), ("2.5.2", root))

    def test_none_when_not_installed(self):
        with fake_install_root("ide", None):
            self.assertIsNone(install.installed_version("ide"))

    def test_none_when_marker_is_blank(self):
        with fake_install_root("ide", "   "):
            self.assertIsNone(install.installed_version("ide"))

    def test_falls_back_to_the_other_install_mode(self):
        """--check must find a system install even without ANTIGRAVITY_INSTALL_MODE."""
        with fake_install_root("ide", None, alt_version="2.5.2") as (_, alt):
            self.assertEqual(install.installed_version("ide"), ("2.5.2", alt))

    def test_prefers_the_current_mode_over_the_fallback(self):
        with fake_install_root("ide", "2.5.2", alt_version="2.1.1") as (root, _):
            self.assertEqual(install.installed_version("ide"), ("2.5.2", root))

    def test_reads_the_explicit_user_or_system_install_root(self):
        with fake_install_root("ide", "2.1.1", alt_version="2.5.2") as (root, alt):
            self.assertEqual(
                install.installed_version_for_mode("ide", False),
                ("2.1.1", root),
            )
            self.assertEqual(
                install.installed_version_for_mode("ide", True),
                ("2.5.2", alt),
            )

    def test_explicit_mode_returns_none_when_that_root_is_missing(self):
        with fake_install_root("ide", None, alt_version="2.5.2"):
            self.assertIsNone(install.installed_version_for_mode("ide", False))
            self.assertEqual(install.installed_version_for_mode("ide", True)[0], "2.5.2")


class CheckProductsTest(unittest.TestCase):
    def run_check(self, products):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                install.check_products(products, download_page())
                code = 0
            except SystemExit as exit_error:
                code = exit_error.code
        return code, out.getvalue()

    def test_exits_zero_when_up_to_date(self):
        with fake_install_root("ide", "2.5.2"):
            code, output = self.run_check(["ide"])

        self.assertEqual(code, 0)
        self.assertIn("up to date", output)

    def test_exits_one_when_an_update_is_available(self):
        with fake_install_root("ide", "2.1.1") as (root, _):
            code, output = self.run_check(["ide"])

        self.assertEqual(code, 1)
        self.assertIn("update available", output)
        self.assertIn(f"installed 2.1.1 at {root}, available 2.5.2", output)

    def test_exits_one_when_not_installed(self):
        with fake_install_root("ide", None):
            code, output = self.run_check(["ide"])

        self.assertEqual(code, 1)
        self.assertIn("not installed", output)

    def test_reports_every_requested_product(self):
        with fake_install_root("ide", "2.5.2"), fake_install_root("app", "2.1.4"):
            code, output = self.run_check(["ide", "app"])

        self.assertEqual(code, 1)
        self.assertIn("Antigravity IDE:", output)
        self.assertIn("Antigravity:", output)
        self.assertIn("To update: app", output)


class SkipWhenCurrentTest(unittest.TestCase):
    """install_product must not re-download a version already in place."""

    @contextlib.contextmanager
    def download_forbidden(self):
        out = io.StringIO()
        with patch.object(install, "download", side_effect=RuntimeError("downloaded")):
            with contextlib.redirect_stdout(out):
                yield out

    def test_skips_when_the_installed_version_matches(self):
        with fake_install_root("ide", "2.5.2") as (root, _):
            with self.download_forbidden() as out:
                changed = install.install_product("ide", download_page())

        self.assertFalse(changed)
        self.assertIn("already installed", out.getvalue())
        self.assertIn(str(root), out.getvalue())

    def test_force_reinstalls_the_same_version(self):
        with fake_install_root("ide", "2.5.2"):
            with self.download_forbidden():
                with self.assertRaises(RuntimeError):
                    install.install_product("ide", download_page(), force=True)

    def test_does_not_skip_on_a_stale_version(self):
        with fake_install_root("ide", "2.1.1"):
            with self.download_forbidden():
                with self.assertRaises(RuntimeError):
                    install.install_product("ide", download_page())

    def test_does_not_skip_because_the_other_install_mode_is_current(self):
        """A user-local install must never satisfy a system install request."""
        with fake_install_root("ide", None, alt_version="2.5.2"):
            with self.download_forbidden():
                with self.assertRaises(RuntimeError):
                    install.install_product("ide", download_page())


class InstallGuiTest(unittest.TestCase):
    @contextlib.contextmanager
    def staging(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            targets = {
                "GUI_DATA": tmp / "share" / "antigravity-installer",
                "GUI_COMMAND": tmp / "bin" / "antigravity-manager",
                "GUI_DESKTOP": tmp / "applications" / "antigravity-manager.desktop",
                "GUI_ICON": tmp / "icons" / "scalable" / "apps" / install.GUI_ICON_FILE,
                "BIN": tmp / "bin",
                "APPS": tmp / "applications",
            }
            with contextlib.ExitStack() as stack:
                for name, value in targets.items():
                    stack.enter_context(patch.object(install, name, value))
                for product, cfg in install.PRODUCTS.items():
                    stack.enter_context(
                        patch.dict(
                            cfg,
                            {
                                "install_root": tmp / "opt" / cfg["install_root"].name,
                                "desktop": targets["APPS"] / cfg["desktop"].name,
                            },
                        )
                    )
                out = io.StringIO()
                stack.enter_context(contextlib.redirect_stdout(out))
                yield targets

    def test_copies_both_scripts_and_makes_them_executable(self):
        with self.staging() as targets:
            self.assertTrue(install.install_gui())

            for name in ("gui.py", "install.py"):
                copied = targets["GUI_DATA"] / name
                self.assertTrue(copied.exists(), name)
                self.assertTrue(copied.stat().st_mode & 0o111, f"{name} not executable")

    def test_launcher_points_at_the_installed_copy(self):
        with self.staging() as targets:
            install.install_gui()

            launcher = targets["GUI_COMMAND"].read_text()
            self.assertIn(str(targets["GUI_DATA"] / "gui.py"), launcher)
            self.assertTrue(targets["GUI_COMMAND"].stat().st_mode & 0o111)

    def test_desktop_entry_executes_the_launcher(self):
        with self.staging() as targets:
            install.install_gui()

            entry = targets["GUI_DESKTOP"].read_text()
            self.assertIn("Type=Application", entry)
            self.assertIn(f"Exec={targets['GUI_COMMAND']}", entry)
            self.assertIn("StartupWMClass=antigravity-manager\n", entry)

    def test_installs_the_icon_and_references_it_by_name(self):
        with self.staging() as targets:
            install.install_gui()

            self.assertTrue(targets["GUI_ICON"].exists())
            self.assertIn("<svg", targets["GUI_ICON"].read_text())
            # A copy next to gui.py gives the window an icon immediately.
            self.assertTrue((targets["GUI_DATA"] / install.GUI_ICON_FILE).exists())
            self.assertIn("Icon=antigravity-manager\n", targets["GUI_DESKTOP"].read_text())

    def test_falls_back_to_a_stock_icon_when_the_svg_is_missing(self):
        with self.staging() as targets:
            with patch.object(install, "GUI_ICON_FILE", "not-shipped.svg"):
                install.install_gui()

            entry = targets["GUI_DESKTOP"].read_text()
            self.assertIn(f"Icon={install.GUI_ICON_FALLBACK}\n", entry)
            self.assertFalse(targets["GUI_ICON"].exists())

    def test_reinstall_overwrites_an_existing_launcher(self):
        with self.staging() as targets:
            install.install_gui()
            targets["GUI_COMMAND"].write_text("#!/bin/sh\nstale\n")
            install.install_gui()

            self.assertNotIn("stale", targets["GUI_COMMAND"].read_text())

    def test_install_gui_refreshes_stale_product_desktop_entry(self):
        with self.staging():
            cfg = install.PRODUCTS["app"]
            target_dir = cfg["install_root"] / cfg["expected_top"]
            target_dir.mkdir(parents=True)
            (target_dir / "antigravity-app").write_text("")
            cfg["desktop"].parent.mkdir(parents=True, exist_ok=True)
            cfg["desktop"].write_text(
                install.product_desktop_entry(cfg, "antigravity")
            )

            install.install_gui()

            updated = cfg["desktop"].read_text()
            self.assertIn("StartupWMClass=antigravity-app\n", updated)
            self.assertTrue(cfg["desktop"].stat().st_mode & 0o111)

    def test_refresh_skips_uninstalled_and_up_to_date_products(self):
        with self.staging():
            cfg = install.PRODUCTS["app"]
            self.assertEqual(install.refresh_installed_product_desktops(), [])
            self.assertFalse(cfg["desktop"].exists())

            target_dir = cfg["install_root"] / cfg["expected_top"]
            target_dir.mkdir(parents=True)
            (target_dir / "antigravity-app").write_text("")
            install.write_product_desktop(cfg, "antigravity-app")

            self.assertEqual(install.refresh_installed_product_desktops(), [])


class GuiRuntimeProblemsTest(unittest.TestCase):
    """--install-gui warns instead of leaving a menu entry that does nothing."""

    @staticmethod
    def probe(returncode):
        return patch.object(
            install.subprocess, "run", return_value=SimpleNamespace(returncode=returncode)
        )

    def test_silent_when_gtk_and_pkexec_are_present(self):
        with patch.object(install.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"):
            with self.probe(0):
                self.assertEqual(install.gui_runtime_problems(), [])

    def test_reports_missing_pygobject(self):
        with patch.object(install.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"):
            with self.probe(1):
                problems = install.gui_runtime_problems()

        self.assertEqual(len(problems), 1)
        self.assertIn("PyGObject", problems[0])
        self.assertIn("python3-gi", problems[0])

    def test_reports_missing_pkexec(self):
        with patch.object(
            install.shutil,
            "which",
            side_effect=lambda name: None if name == "pkexec" else f"/usr/bin/{name}",
        ):
            with self.probe(0):
                problems = install.gui_runtime_problems()

        self.assertEqual(len(problems), 1)
        self.assertIn("pkexec", problems[0])

    def test_reports_both(self):
        with patch.object(install.shutil, "which", return_value=None):
            with self.probe(1):
                problems = install.gui_runtime_problems()

        self.assertEqual(len(problems), 2)


class ExtractDownloadVersionTest(unittest.TestCase):
    def test_extracts_version_from_ide_download_url(self):
        self.assertEqual(install.extract_download_version(IDE_URL), "2.5.2")

    def test_extracts_version_from_app_download_url(self):
        self.assertEqual(install.extract_download_version(APP_URL), "2.8.0")

    def test_unknown_when_no_version_in_url(self):
        url = "https://example.com/linux-x64/Antigravity.tar.gz"

        self.assertEqual(install.extract_download_version(url), "unknown")


class ManagerSelfUpdateTest(unittest.TestCase):
    def test_parses_and_compares_manager_versions(self):
        self.assertEqual(
            install.parse_manager_version('#!/usr/bin/env python3\nMANAGER_VERSION = "1.4.0"\n'),
            "1.4.0",
        )
        self.assertIsNone(install.parse_manager_version("print('hi')\n"))
        self.assertGreater(install.version_key("1.10.0"), install.version_key("1.3.0"))

    def test_check_manager_update_detects_newer_version(self):
        with patch.object(install, "MANAGER_VERSION", "1.3.0"), \
             patch.object(install, "fetch_text", return_value='MANAGER_VERSION = "1.4.0"\n'):
            info = install.check_manager_update()
        self.assertEqual(info, {"current": "1.3.0", "latest": "1.4.0", "update_available": True})

    def test_check_manager_update_reports_up_to_date_or_unparseable(self):
        with patch.object(install, "MANAGER_VERSION", "1.3.0"), \
             patch.object(install, "fetch_text", return_value='MANAGER_VERSION = "1.3.0"\n'):
            self.assertFalse(install.check_manager_update()["update_available"])

        with patch.object(install, "fetch_text", return_value="invalid"):
            info = install.check_manager_update()
        self.assertIsNone(info["latest"])
        self.assertFalse(info["update_available"])

    def test_update_manager_downloads_files_and_runs_install_gui(self):
        def fake_download(url, dest, progress=None):
            if url.endswith("install.py") or url.endswith("gui.py"):
                dest.write_text("#!/usr/bin/env python3\n")
            elif url.endswith(".svg"):
                dest.write_text("<svg></svg>")
            if progress:
                progress(10, 10)

        with patch.object(install, "download", side_effect=fake_download), \
             patch.object(install.subprocess, "run") as run_mock, \
             patch("builtins.print") as print_mock:
            self.assertTrue(install.update_manager(progress=True))

        cmd = run_mock.call_args.args[0]
        self.assertEqual(cmd[-1], "--install-gui")
        self.assertTrue(cmd[1].endswith("install.py"))
        progress_lines = [
            c.args[0] for c in print_mock.call_args_list
            if c.args and str(c.args[0]).startswith(install.PROGRESS_PREFIX)
        ]
        self.assertTrue(any('"product": "manager"' in line for line in progress_lines))

    def test_update_manager_rejects_non_python_download(self):
        def fake_download(_url, dest, progress=None):
            dest.write_text("<html>502 Bad Gateway</html>")

        with patch.object(install, "download", side_effect=fake_download):
            with self.assertRaisesRegex(SystemExit, "Downloaded file is not install.py"):
                install.update_manager()

    def test_cli_version_prints_manager_version_and_exits_zero(self):
        out = io.StringIO()
        with patch.object(install.sys, "argv", ["install.py", "--version"]), \
             contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as raised:
                install.main()
        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"antigravity-installer {install.MANAGER_VERSION}")

    def test_cli_update_manager_skips_download_page(self):
        with patch.object(install.sys, "argv", ["install.py", "--update-manager"]), \
             patch.object(install.os, "uname", return_value=SimpleNamespace(machine="x86_64")), \
             patch.object(install, "fetch_text") as fetch_mock, \
             patch.object(install, "update_manager", return_value=True) as update_mock, \
             patch.object(install.shutil, "which", return_value=None):
            install.main()

        fetch_mock.assert_not_called()
        update_mock.assert_called_once_with(progress=False)


class CleanPreviousAndUninstallTest(unittest.TestCase):
    @contextlib.contextmanager
    def product_layout(self, product):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            root = tmp / "opt" / install.PRODUCTS[product]["install_root"].name
            previous = root.with_suffix(".previous")
            staged = root.with_suffix(".new")
            command = tmp / "bin" / install.PRODUCTS[product]["command"].name
            desktop = tmp / "applications" / install.PRODUCTS[product]["desktop"].name
            icon = tmp / "icons" / install.PRODUCTS[product]["icon"].name
            legacy_restart = tmp / "bin" / "antigravity-restart"
            user_data = tmp / "user-config"
            for directory in (root, previous, staged, user_data):
                directory.mkdir(parents=True)
                (directory / "file").write_text("data")
            for file_path in (command, desktop, icon, legacy_restart):
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text("content")
            overrides = {
                "install_root": root,
                "command": command,
                "desktop": desktop,
                "icon": icon,
            }
            with patch.dict(install.PRODUCTS[product], overrides), \
                 patch.object(install, "LEGACY_APP_RESTART_COMMAND", legacy_restart), \
                 contextlib.redirect_stdout(io.StringIO()):
                yield {
                    "root": root,
                    "previous": previous,
                    "staged": staged,
                    "command": command,
                    "desktop": desktop,
                    "icon": icon,
                    "legacy_restart": legacy_restart,
                    "user_data": user_data,
                }

    def test_clean_previous_removes_only_backup_directory(self):
        with self.product_layout("ide") as paths:
            self.assertTrue(install.clean_previous(["ide"]))
            self.assertFalse(paths["previous"].exists())
            self.assertTrue(paths["root"].exists())
            self.assertTrue(paths["command"].exists())
            self.assertFalse(install.clean_previous(["ide"]))

    def test_clean_previous_without_products_cleans_all(self):
        with self.product_layout("app") as app_paths, self.product_layout("ide") as ide_paths:
            self.assertTrue(install.clean_previous([]))
            self.assertFalse(app_paths["previous"].exists())
            self.assertFalse(ide_paths["previous"].exists())
            self.assertTrue(app_paths["root"].exists())
            self.assertTrue(ide_paths["root"].exists())

    def test_uninstall_product_removes_installed_files_and_keeps_user_data(self):
        with self.product_layout("app") as paths:
            self.assertTrue(install.uninstall_product("app"))
            for key in ("root", "previous", "staged", "command", "desktop", "icon", "legacy_restart"):
                self.assertFalse(paths[key].exists(), key)
            self.assertTrue(paths["user_data"].exists())
            self.assertFalse(install.uninstall_product("app"))

    def test_uninstall_gui_removes_manager_files(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            gui_data = tmp / "share" / "antigravity-installer"
            gui_cmd = tmp / "bin" / "antigravity-manager"
            gui_desktop = tmp / "applications" / "antigravity-manager.desktop"
            gui_icon = tmp / "icons" / "scalable" / "apps" / install.GUI_ICON_FILE
            gui_data.mkdir(parents=True)
            (gui_data / "gui.py").write_text("#!/usr/bin/env python3\n")
            for path in (gui_cmd, gui_desktop, gui_icon):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x")
            with patch.object(install, "GUI_DATA", gui_data), \
                 patch.object(install, "GUI_COMMAND", gui_cmd), \
                 patch.object(install, "GUI_DESKTOP", gui_desktop), \
                 patch.object(install, "GUI_ICON", gui_icon), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(install.uninstall_gui())
                for path in (gui_data, gui_cmd, gui_desktop, gui_icon):
                    self.assertFalse(path.exists())
                self.assertFalse(install.uninstall_gui())

    def test_cli_clean_previous_skips_download_page(self):
        with patch.object(install.sys, "argv", ["install.py", "--clean-previous"]), \
             patch.object(install, "fetch_text") as fetch_mock, \
             patch.object(install, "clean_previous", return_value=True) as clean_mock:
            install.main()

        fetch_mock.assert_not_called()
        clean_mock.assert_called_once_with([], progress=False)

    def test_cli_uninstall_skips_download_page_and_refreshes_caches(self):
        with patch.object(install.sys, "argv", ["install.py", "--uninstall", "ide", "--uninstall-gui"]), \
             patch.object(install, "fetch_text") as fetch_mock, \
             patch.object(install, "uninstall_product", return_value=True) as prod_mock, \
             patch.object(install, "uninstall_gui", return_value=True) as gui_mock, \
             patch.object(install, "refresh_desktop_caches") as cache_mock:
            install.main()

        fetch_mock.assert_not_called()
        prod_mock.assert_called_once_with("ide", progress=False)
        gui_mock.assert_called_once_with(progress=False)
        cache_mock.assert_called_once_with()

    def test_cli_uninstall_rejects_ambiguous_or_conflicting_flags(self):
        invalid_invocations = [
            ["install.py", "--uninstall"],
            ["install.py", "ide", "--uninstall-gui"],
            ["install.py", "--uninstall", "ide", "--install-gui"],
            ["install.py", "--clean-previous", "--uninstall-gui"],
        ]
        for argv in invalid_invocations:
            with self.subTest(argv=argv):
                with patch.object(install.sys, "argv", argv), \
                     contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        install.main()
                self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
