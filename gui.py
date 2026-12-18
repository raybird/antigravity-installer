#!/usr/bin/env python3
"""GTK front end for install.py.

The GUI deliberately keeps version and installation decisions in install.py.
It adds a focused presentation layer around that shared installer so the
selected installation target, current state, and next action stay explicit.
"""
import os
import json
import shlex
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM_PYTHON = "/usr/bin/python3"

try:
    import gi
except ModuleNotFoundError:
    # PyGObject is a system package, so a pyenv or venv interpreter usually
    # cannot see it. Re-exec once under the system Python before giving up.
    if os.environ.get("ANTIGRAVITY_GUI_REEXEC") != "1" and Path(SYSTEM_PYTHON).exists():
        os.environ["ANTIGRAVITY_GUI_REEXEC"] = "1"
        os.execv(SYSTEM_PYTHON, [SYSTEM_PYTHON, str(Path(__file__).resolve()), *sys.argv[1:]])
    raise SystemExit(
        "gui.py needs PyGObject. On Ubuntu: sudo apt install python3-gi gir1.2-gtk-3.0"
    )

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

sys.path.insert(0, str(HERE))
import install  # noqa: E402


PRODUCT_ORDER = ["app", "ide"]
PRODUCT_ICONS = {
    "app": "application-x-executable-symbolic",
    "ide": "text-editor-symbolic",
}
INSTALLABLE_STATES = {"missing", "update"}
STATUS_META = {
    "checking": ("status_checking", "process-working-symbolic", "status-checking"),
    "latest": ("status_latest", "emblem-ok-symbolic", "status-latest"),
    "update": ("status_update", "software-update-available-symbolic", "status-update"),
    "missing": ("status_missing", "list-add-symbolic", "status-missing"),
    "error": ("status_error", "dialog-error-symbolic", "status-error"),
    "unknown": ("status_unknown", "dialog-warning-symbolic", "status-error"),
}
STATUS_CLASSES = {meta[2] for meta in STATUS_META.values()}

SUPPORTED_LANGUAGES = ("zh-TW", "en")
LANGUAGE_LABELS = {
    "zh-TW": "繁體中文",
    "en": "English",
}
CONFIG_PATH = Path.home() / ".config" / "antigravity-manager" / "config.json"

TRANSLATIONS = {
    "zh-TW": {
        "header_subtitle": "v{version} · Linux x86_64",
        "tooltip_language": "切換介面語言",
        "tooltip_about": "關於 Antigravity Manager",
        "tooltip_refresh": "重新檢查官方版本",
        "about_comments": "管理 Google Antigravity 與 Antigravity IDE 的 Linux 安裝、更新、移除與舊版備份清理。",
        "hero_title": "管理 Antigravity",
        "hero_subtitle": "查看版本狀態，選擇安裝位置並保持工具更新。",
        "summary_checking": "正在檢查官方版本…",
        "summary_installed_count": "{installed}/{total} 已安裝",
        "summary_actionable": "{count} 個項目可安裝或更新",
        "summary_all_latest": "全部已是最新",
        "product_desc_app": "用於建立與執行 Antigravity 工作流程的 Agent 平台",
        "product_desc_ide": "用於開發 Antigravity 專案的整合開發環境",
        "status_checking": "檢查中",
        "status_latest": "已是最新",
        "status_update": "可更新",
        "status_missing": "未安裝",
        "status_error": "檢查失敗",
        "status_unknown": "版本未知",
        "version_installed": "已安裝",
        "version_latest": "官方最新",
        "version_unknown": "未知",
        "path_not_checked": "尚未檢查",
        "path_checking": "正在讀取官方版本…",
        "path_retry": "請重新檢查",
        "path_installed_at": "安裝位置：{path}",
        "path_other_installed": "目標尚未安裝 · 另一位置已有 {version}",
        "path_target": "目標：{target}",
        "btn_install": "安裝",
        "btn_update": "更新",
        "btn_uninstall": "移除",
        "btn_wait_check": "等待檢查",
        "btn_all_latest": "全部已是最新",
        "btn_install_update_count": "安裝／更新 {count} 個項目",
        "btn_clean_previous_count": "清理舊版備份（{count}）",
        "btn_no_previous": "無舊版備份",
        "tooltip_clean_previous": "刪除更新後保留的 .previous 舊版目錄以釋放空間",
        "section_target": "安裝位置",
        "target_user": "僅目前使用者",
        "target_user_detail": "~/.local · 不需要授權",
        "target_system": "系統範圍",
        "target_system_detail": "/opt · 需要管理員授權",
        "target_label_system": "系統範圍（/opt）",
        "target_label_user": "目前使用者（~/.local）",
        "target_hint_system": "下一次安裝會寫入 /opt，並要求授權",
        "target_hint_user": "只影響目前使用者，不需要授權",
        "action_note": "將安裝到 {target}。",
        "log_expander": "顯示安裝記錄",
        "status_fetching_page": "正在讀取官方下載頁…",
        "status_switched_target": "已切換安裝位置：{target}",
        "status_switched_lang": "已切換介面語言：{label}",
        "status_check_failed": "檢查失敗，請檢查網路後重新檢查",
        "log_check_failed": "檢查失敗: {message}\n",
        "log_check_done": "版本檢查完成：{summary}\n",
        "progress_post_install_check_failed": "已完成，但版本檢查失敗，請重新檢查",
        "progress_post_install_done": "完成，已重新檢查版本",
        "banner_restart": "Antigravity Manager 已更新至最新版本，重新啟動即可使用新版介面。",
        "btn_restart_manager": "重新啟動管理器",
        "banner_update_available": "發現新版 Antigravity Manager（目前 v{current} → 最新 v{latest}）",
        "btn_update_manager_now": "立即更新管理器",
        "btn_update_manager": "更新管理器",
        "dialog_cancel": "取消",
        "dialog_continue": "繼續",
        "dialog_title_system_install": "確認系統安裝",
        "dialog_heading_install": "要將 {names} 安裝到系統範圍嗎？",
        "dialog_body_install": "接下來會出現系統管理員授權視窗，安裝位置為 /opt。",
        "dialog_heading_manager_update": "要將 Antigravity Manager 更新到系統範圍嗎？",
        "dialog_body_manager_update": "接下來會出現系統管理員授權視窗，將更新系統內的管理器檔案與桌面捷徑。",
        "dialog_title_uninstall": "確認移除",
        "dialog_heading_uninstall": "要從{target}移除 {names} 嗎？",
        "dialog_body_uninstall": "此操作只會移除程式本體、啟動器與 .previous 舊版備份，不會刪除個人設定與對話資料。{auth}",
        "dialog_auth_note": "接下來會出現系統管理員授權視窗。",
        "dialog_auth_note_newline": "\n接下來會出現系統管理員授權視窗。",
        "dialog_title_clean": "確認清理舊版備份",
        "dialog_heading_clean": "要刪除 {count} 個舊版備份目錄嗎？",
        "dialog_body_clean": "將刪除以下目錄：\n{paths}{auth}",
        "btn_clean": "清理",
        "status_nothing_to_install": "目前沒有需要安裝或更新的項目",
        "status_cancelled_install": "已取消安裝",
        "status_cancelled_manager": "已取消更新管理器",
        "status_cancelled_uninstall": "已取消移除",
        "status_cancelled_clean": "已取消清理舊版備份",
        "status_not_installed_target": "目標位置未安裝該項目",
        "status_no_previous_backups": "目前沒有可清理的舊版備份",
        "status_installing": "正在安裝 {names}，請稍候…",
        "status_updating_manager": "正在更新 Antigravity Manager，請稍候…",
        "status_uninstalling": "正在移除 {names}，請稍候…",
        "status_cleaning": "正在清理舊版備份，請稍候…",
        "log_start_install": "\n開始安裝：{names}\n$ {cmd}\n",
        "log_start_manager_update": "\n開始更新 Antigravity Manager\n$ {cmd}\n",
        "log_start_uninstall": "\n開始移除：{names}\n$ {cmd}\n",
        "log_start_clean": "\n開始清理舊版備份\n$ {cmd}\n",
        "progress_wait_auth": "等待系統授權…",
        "progress_prepare_install": "正在準備安裝…",
        "progress_prepare_manager": "正在準備更新管理器…",
        "progress_prepare_uninstall": "正在準備移除…",
        "progress_prepare_clean": "正在清理舊版備份…",
        "progress_download_pct": "{name} · 下載 {pct} · {received} / {total}",
        "progress_download_unknown": "{name} · 正在下載 · {received}",
        "phase_extract": "正在解壓縮…",
        "phase_copy": "正在寫入安裝檔案…",
        "phase_configure": "正在設定啟動器與圖示…",
        "phase_uninstall": "正在移除…",
        "phase_clean": "正在清理舊版備份…",
        "phase_done": "此項目已完成，正在準備下一步…",
        "log_exec_error": "無法執行安裝程式: {error}\n",
        "log_manager_updated": "Antigravity Manager 已更新，請重新啟動管理器以套用新版。\n",
        "log_uninstall_done": "移除完成，正在重新檢查版本…\n",
        "log_clean_done": "舊版備份清理完成，正在重新檢查版本…\n",
        "log_install_done": "安裝完成，正在重新檢查版本…\n",
        "progress_update_done": "更新完成，正在重新檢查版本…",
        "progress_uninstall_done": "移除完成，正在重新檢查版本…",
        "progress_clean_done": "清理完成，正在重新檢查版本…",
        "progress_install_done": "安裝完成，正在重新檢查版本…",
        "action_label_install": "安裝",
        "action_label_manager": "更新管理器",
        "action_label_uninstall": "移除",
        "action_label_clean": "清理舊版備份",
        "err_auth_cancelled": "已取消授權，未進行{action}",
        "err_installer_not_found": "找不到安裝程式：{error}",
        "err_action_failed": "{action}失敗（結束碼 {code}）",
        "list_sep": "、",
    },
    "en": {
        "header_subtitle": "v{version} · Linux x86_64",
        "tooltip_language": "Switch interface language",
        "tooltip_about": "About Antigravity Manager",
        "tooltip_refresh": "Recheck official versions",
        "about_comments": "Manage Linux installation, updates, removal, and previous backup cleanup for Google Antigravity and Antigravity IDE.",
        "hero_title": "Manage Antigravity",
        "hero_subtitle": "Check versions, choose an install location, and keep your tools up to date.",
        "summary_checking": "Checking official versions…",
        "summary_installed_count": "{installed}/{total} installed",
        "summary_actionable": "{count} item(s) ready to install or update",
        "summary_all_latest": "Everything is up to date",
        "product_desc_app": "Agent platform for building and running Antigravity workflows",
        "product_desc_ide": "Development environment for working with Antigravity projects",
        "status_checking": "Checking",
        "status_latest": "Up to date",
        "status_update": "Update available",
        "status_missing": "Not installed",
        "status_error": "Check failed",
        "status_unknown": "Unknown version",
        "version_installed": "Installed",
        "version_latest": "Latest",
        "version_unknown": "Unknown",
        "path_not_checked": "Not checked yet",
        "path_checking": "Fetching official versions…",
        "path_retry": "Please retry check",
        "path_installed_at": "Location: {path}",
        "path_other_installed": "Not installed here · {version} exists in the other location",
        "path_target": "Target: {target}",
        "btn_install": "Install",
        "btn_update": "Update",
        "btn_uninstall": "Uninstall",
        "btn_wait_check": "Waiting for check",
        "btn_all_latest": "All up to date",
        "btn_install_update_count": "Install / Update ({count})",
        "btn_clean_previous_count": "Clean backups ({count})",
        "btn_no_previous": "No backups",
        "tooltip_clean_previous": "Remove .previous backup directories kept after updates to free disk space",
        "section_target": "Install Location",
        "target_user": "Current user only",
        "target_user_detail": "~/.local · No elevation required",
        "target_system": "System-wide",
        "target_system_detail": "/opt · Administrator authentication required",
        "target_label_system": "System-wide (/opt)",
        "target_label_user": "Current user (~/.local)",
        "target_hint_system": "Next install writes to /opt and prompts for authentication",
        "target_hint_user": "Affects only the current user; no authentication required",
        "action_note": "Will install to {target}.",
        "log_expander": "Show install log",
        "status_fetching_page": "Fetching official download page…",
        "status_switched_target": "Switched install location: {target}",
        "status_switched_lang": "Language switched to: {label}",
        "status_check_failed": "Version check failed. Check your network and try again.",
        "log_check_failed": "Check failed: {message}\n",
        "log_check_done": "Version check complete: {summary}\n",
        "progress_post_install_check_failed": "Completed, but version check failed. Please refresh.",
        "progress_post_install_done": "Completed; versions refreshed",
        "banner_restart": "Antigravity Manager has been updated. Restart to use the new version.",
        "btn_restart_manager": "Restart Manager",
        "banner_update_available": "New Antigravity Manager available (v{current} → v{latest})",
        "btn_update_manager_now": "Update Manager",
        "btn_update_manager": "Update Manager",
        "dialog_cancel": "Cancel",
        "dialog_continue": "Continue",
        "dialog_title_system_install": "Confirm System Install",
        "dialog_heading_install": "Install {names} system-wide?",
        "dialog_body_install": "An administrator authentication dialog will appear next. Files will be installed under /opt.",
        "dialog_heading_manager_update": "Update Antigravity Manager system-wide?",
        "dialog_body_manager_update": "An administrator authentication dialog will appear next to update the manager files and desktop entry.",
        "dialog_title_uninstall": "Confirm Uninstall",
        "dialog_heading_uninstall": "Uninstall {names} from {target}?",
        "dialog_body_uninstall": "This removes the application files, launcher, and .previous backups without deleting personal settings or chat data. {auth}",
        "dialog_auth_note": "An administrator authentication dialog will appear next.",
        "dialog_auth_note_newline": "\nAn administrator authentication dialog will appear next.",
        "dialog_title_clean": "Confirm Backup Cleanup",
        "dialog_heading_clean": "Remove {count} previous backup director(y/ies)?",
        "dialog_body_clean": "The following directories will be removed:\n{paths}{auth}",
        "btn_clean": "Clean",
        "status_nothing_to_install": "Nothing to install or update",
        "status_cancelled_install": "Installation cancelled",
        "status_cancelled_manager": "Manager update cancelled",
        "status_cancelled_uninstall": "Uninstall cancelled",
        "status_cancelled_clean": "Backup cleanup cancelled",
        "status_not_installed_target": "Not installed in the selected location",
        "status_no_previous_backups": "No previous backups to clean",
        "status_installing": "Installing {names}…",
        "status_updating_manager": "Updating Antigravity Manager…",
        "status_uninstalling": "Uninstalling {names}…",
        "status_cleaning": "Cleaning previous backups…",
        "log_start_install": "\nStarting install: {names}\n$ {cmd}\n",
        "log_start_manager_update": "\nStarting Antigravity Manager update\n$ {cmd}\n",
        "log_start_uninstall": "\nStarting uninstall: {names}\n$ {cmd}\n",
        "log_start_clean": "\nStarting backup cleanup\n$ {cmd}\n",
        "progress_wait_auth": "Waiting for authentication…",
        "progress_prepare_install": "Preparing installation…",
        "progress_prepare_manager": "Preparing manager update…",
        "progress_prepare_uninstall": "Preparing uninstall…",
        "progress_prepare_clean": "Cleaning previous backups…",
        "progress_download_pct": "{name} · Downloading {pct} · {received} / {total}",
        "progress_download_unknown": "{name} · Downloading · {received}",
        "phase_extract": "Extracting…",
        "phase_copy": "Writing files…",
        "phase_configure": "Configuring launcher and icons…",
        "phase_uninstall": "Uninstalling…",
        "phase_clean": "Cleaning previous backups…",
        "phase_done": "Step complete, preparing next…",
        "log_exec_error": "Could not run installer: {error}\n",
        "log_manager_updated": "Antigravity Manager updated. Restart the manager to apply the new version.\n",
        "log_uninstall_done": "Uninstall complete, rechecking versions…\n",
        "log_clean_done": "Previous backups cleaned, rechecking versions…\n",
        "log_install_done": "Installation complete, rechecking versions…\n",
        "progress_update_done": "Update complete, rechecking versions…",
        "progress_uninstall_done": "Uninstall complete, rechecking versions…",
        "progress_clean_done": "Cleanup complete, rechecking versions…",
        "progress_install_done": "Installation complete, rechecking versions…",
        "action_label_install": "Install",
        "action_label_manager": "Manager update",
        "action_label_uninstall": "Uninstall",
        "action_label_clean": "Backup cleanup",
        "err_auth_cancelled": "Authentication cancelled; {action} aborted",
        "err_installer_not_found": "Installer not found: {error}",
        "err_action_failed": "{action} failed (exit code {code})",
        "list_sep": ", ",
    },
}


def normalize_language(value):
    """Map a locale or preference string to a supported language code."""
    if not value:
        return None
    token = str(value).split(":", 1)[0].split(".", 1)[0].split("@", 1)[0].strip().lower()
    if not token:
        return None
    normalized = token.replace("_", "-")
    if normalized in {"zh-tw", "zh-hk", "zh-mo", "zh-hant"} or normalized.startswith("zh-hant-"):
        return "zh-TW"
    if normalized == "en" or normalized.startswith("en-") or normalized in {"c", "posix"}:
        return "en"
    return None


def detect_system_language(env=None):
    """Detect the preferred language from environment variables."""
    environ = os.environ if env is None else env
    for key in ("ANTIGRAVITY_LANG", "LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        lang = normalize_language(environ.get(key))
        if lang:
            return lang
    return "en"


def load_language_preference(config_path=None, env=None):
    """Load saved language preference, with ANTIGRAVITY_LANG override and system fallback."""
    environ = os.environ if env is None else env
    override = normalize_language(environ.get("ANTIGRAVITY_LANG"))
    if override:
        return override
    path = CONFIG_PATH if config_path is None else Path(config_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        saved = normalize_language(data.get("language"))
        if saved:
            return saved
    except (OSError, ValueError, AttributeError):
        pass
    return detect_system_language(environ)


def save_language_preference(lang, config_path=None):
    """Persist the chosen language code to the user's config file."""
    if lang not in SUPPORTED_LANGUAGES:
        return
    path = CONFIG_PATH if config_path is None else Path(config_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"language": lang}, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def translate(lang, key, **kwargs):
    """Look up a translated string for lang, falling back to English."""
    table = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    template = table.get(key, TRANSLATIONS["en"][key])
    return template.format(**kwargs) if kwargs else template

APP_CSS = """
.hero {
  border-left: 4px solid #7C6BFF;
  padding-left: 12px;
}

.hero-title {
  font-size: 20px;
  font-weight: 700;
}

.hero-subtitle,
.product-description,
.version-caption,
.target-detail,
.status-line {
  color: @insensitive_fg_color;
}

.summary-card {
  background-color: @theme_selected_bg_color;
  border-radius: 10px;
  padding: 8px 12px;
}

.summary-count {
  font-size: 20px;
  font-weight: 700;
}

.section-label {
  font-weight: 700;
}

.product-card,
.target-card {
  background-color: @theme_base_color;
  border: 1px solid @borders;
  border-radius: 10px;
}

.product-card:hover {
  border-color: #7C6BFF;
}

.product-name {
  font-size: 15px;
  font-weight: 700;
}

.version-value {
  font-family: monospace;
  font-weight: 600;
}

.version-arrow {
  color: #7C6BFF;
  font-size: 16px;
  font-weight: 700;
}

.status-badge {
  border-radius: 999px;
  padding: 4px 8px;
  font-weight: 600;
}

.status-latest {
  background-color: #dcefe1;
  color: #216e39;
}

.status-update {
  background-color: #e5e0ff;
  color: #4937b8;
}

.status-missing {
  background-color: #eeeef0;
  color: #55555c;
}

.status-checking {
  background-color: #eeeef0;
  color: #55555c;
}

.status-error {
  background-color: #f8dfdf;
  color: #a12626;
}

.target-card {
  padding: 0;
}

.target-option {
  border-radius: 8px;
  padding: 6px;
}

.target-option:hover {
  background-color: @theme_unfocused_bg_color;
}
"""


def _installer_command(args, system_mode):
    base = [sys.executable, "-u", str(HERE / "install.py"), "--progress-json", *args]
    if not system_mode:
        return base
    # pkexec drops the environment, so the install mode is passed through env(1).
    return ["pkexec", "env", "ANTIGRAVITY_INSTALL_MODE=system", *base]


def install_command(products, system_mode):
    """Build the argv that installs the given products."""
    return _installer_command(products, system_mode)


def manager_update_command(system_mode):
    """Build the argv that updates Antigravity Manager itself."""
    return _installer_command(["--update-manager"], system_mode)


def uninstall_command(products, system_mode):
    """Build the argv that uninstalls the given products."""
    return _installer_command(["--uninstall", *products], system_mode)


def clean_previous_command(products, system_mode):
    """Build the argv that cleans .previous backups for the given products."""
    return _installer_command(["--clean-previous", *products], system_mode)


class ManagerWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Antigravity Manager")
        self.set_default_size(720, 680)
        self.set_size_request(560, 480)
        self.set_border_width(0)

        icon_file = HERE / "antigravity-manager.svg"
        if icon_file.exists():
            self.set_icon_from_file(str(icon_file))
        else:
            self.set_icon_name("antigravity-manager")

        self.lang = load_language_preference()
        self.busy = False
        self.check_ready = False
        self.results = {}
        self.rows = {}
        self.manager_update_info = None
        self.manager_updated_pending_restart = False
        self.active_install_kind = "products"
        self.progress_timer = None
        self.install_progress_active = False
        self.connect("destroy", lambda _window: self.stop_progress_pulse())
        self.system_mode = self.preferred_install_mode()

        self.load_css()
        self.build_header()
        self.build_body()

        self.user_radio.set_active(not self.system_mode)
        self.system_radio.set_active(self.system_mode)
        self.apply_language()
        self.refresh()

    def tr(self, key, **kwargs):
        return translate(getattr(self, "lang", "zh-TW"), key, **kwargs)

    # -- construction ----------------------------------------------------

    @staticmethod
    def load_css():
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS.encode("utf-8"))
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def build_header(self):
        self.header = Gtk.HeaderBar()
        self.header.set_title("Antigravity Manager")
        self.header.set_subtitle(self.tr("header_subtitle", version=install.MANAGER_VERSION))
        self.header.set_show_close_button(True)
        self.set_titlebar(self.header)

        self.about_button = Gtk.Button.new_from_icon_name(
            "help-about-symbolic",
            Gtk.IconSize.BUTTON,
        )
        self.about_button.set_tooltip_text(self.tr("tooltip_about"))
        self.about_button.connect("clicked", lambda _button: self.show_about_dialog())
        self.header.pack_end(self.about_button)

        self.lang_button = Gtk.MenuButton()
        self.lang_button.set_image(
            Gtk.Image.new_from_icon_name("preferences-desktop-locale-symbolic", Gtk.IconSize.BUTTON)
        )
        self.lang_button.set_tooltip_text(self.tr("tooltip_language"))
        self.lang_popover = Gtk.Popover.new(self.lang_button)
        lang_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        lang_box.set_border_width(8)
        self.lang_radios = {}
        group = None
        for code in SUPPORTED_LANGUAGES:
            radio = Gtk.RadioButton.new_with_label_from_widget(group, LANGUAGE_LABELS[code])
            if group is None:
                group = radio
            radio.set_active(code == self.lang)
            radio.connect("toggled", self.on_language_selected, code)
            lang_box.pack_start(radio, False, False, 0)
            self.lang_radios[code] = radio
        lang_box.show_all()
        self.lang_popover.add(lang_box)
        self.lang_button.set_popover(self.lang_popover)
        self.header.pack_end(self.lang_button)

        self.refresh_button = Gtk.Button.new_from_icon_name(
            "view-refresh-symbolic",
            Gtk.IconSize.BUTTON,
        )
        self.refresh_button.set_tooltip_text(self.tr("tooltip_refresh"))
        self.refresh_button.connect("clicked", lambda _button: self.refresh())
        self.header.pack_end(self.refresh_button)

    def on_language_selected(self, button, code):
        if not button.get_active() or code == self.lang:
            return
        self.lang = code
        save_language_preference(code)
        self.lang_popover.popdown()
        self.apply_language()
        if not self.busy:
            self.status_bar.set_text(self.tr("status_switched_lang", label=LANGUAGE_LABELS[code]))

    def apply_language(self):
        self.header.set_subtitle(self.tr("header_subtitle", version=install.MANAGER_VERSION))
        self.about_button.set_tooltip_text(self.tr("tooltip_about"))
        self.lang_button.set_tooltip_text(self.tr("tooltip_language"))
        self.refresh_button.set_tooltip_text(self.tr("tooltip_refresh"))
        self.hero_title_label.set_text(self.tr("hero_title"))
        self.hero_subtitle_label.set_text(self.tr("hero_subtitle"))
        self.target_title_label.set_text(self.tr("section_target"))
        self.user_radio.set_label(self.tr("target_user"))
        self.user_detail_label.set_text(self.tr("target_user_detail"))
        self.system_radio.set_label(self.tr("target_system"))
        self.system_detail_label.set_text(self.tr("target_system_detail"))
        self.clean_button.set_tooltip_text(self.tr("tooltip_clean_previous"))
        self.log_expander.set_label(self.tr("log_expander"))
        for product, row in self.rows.items():
            row["description"].set_text(self.tr(f"product_desc_{product}"))
            row["installed_caption"].set_text(self.tr("version_installed"))
            row["latest_caption"].set_text(self.tr("version_latest"))
            row["uninstall"].set_label(self.tr("btn_uninstall"))
            if product in self.results:
                self.render_product(product)
            else:
                row["path"].set_text(
                    self.tr("path_checking") if self.busy else self.tr("path_not_checked")
                )
                row["action"].set_label(self.tr("btn_update"))
                self.set_row_state(product, "checking" if self.busy else "error" if not self.check_ready and not self.busy else "checking")
        self.update_target_view()
        self.update_manager_banner()

    def show_about_dialog(self):
        dialog = Gtk.AboutDialog(transient_for=self, modal=True)
        dialog.set_program_name("Antigravity Manager")
        dialog.set_version(f"v{install.MANAGER_VERSION}")
        dialog.set_comments(self.tr("about_comments"))
        dialog.set_website(f"https://github.com/{install.MANAGER_REPO}")
        dialog.set_website_label(f"github.com/{install.MANAGER_REPO}")
        icon_file = HERE / "antigravity-manager.svg"
        if icon_file.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(icon_file), 64, 64, True,
                )
                dialog.set_logo(pixbuf)
            except GLib.Error:
                dialog.set_logo_icon_name("antigravity-manager")
        else:
            dialog.set_logo_icon_name("antigravity-manager")
        dialog.run()
        dialog.destroy()

    def build_body(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_border_width(12)
        self.add(outer)

        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hero.get_style_context().add_class("hero")
        hero_icon = self.manager_image(40)
        hero.pack_start(hero_icon, False, False, 0)

        hero_copy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.hero_title_label = Gtk.Label(label=self.tr("hero_title"), xalign=0)
        self.hero_title_label.get_style_context().add_class("hero-title")
        self.hero_subtitle_label = Gtk.Label(
            label=self.tr("hero_subtitle"),
            xalign=0,
        )
        self.hero_subtitle_label.set_line_wrap(True)
        self.hero_subtitle_label.get_style_context().add_class("hero-subtitle")
        hero_copy.pack_start(self.hero_title_label, False, False, 0)
        hero_copy.pack_start(self.hero_subtitle_label, False, False, 0)
        hero.pack_start(hero_copy, True, True, 0)

        summary_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        summary_card.set_halign(Gtk.Align.END)
        summary_card.get_style_context().add_class("summary-card")
        self.summary_count = Gtk.Label(label="—", xalign=1)
        self.summary_count.get_style_context().add_class("summary-count")
        self.summary_detail = Gtk.Label(label=self.tr("summary_checking"), xalign=1)
        self.summary_detail.get_style_context().add_class("hero-subtitle")
        summary_card.pack_start(self.summary_count, False, False, 0)
        summary_card.pack_start(self.summary_detail, False, False, 0)
        hero.pack_end(summary_card, False, False, 0)
        outer.pack_start(hero, False, False, 0)

        self.manager_banner = Gtk.Frame()
        self.manager_banner.set_shadow_type(Gtk.ShadowType.NONE)
        self.manager_banner.get_style_context().add_class("target-card")
        self.manager_banner.set_no_show_all(True)
        self.manager_banner.set_visible(False)
        banner_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        banner_row.set_border_width(8)
        banner_icon = Gtk.Image.new_from_icon_name(
            "software-update-available-symbolic",
            Gtk.IconSize.MENU,
        )
        banner_row.pack_start(banner_icon, False, False, 0)
        self.manager_banner_label = Gtk.Label(xalign=0)
        self.manager_banner_label.set_line_wrap(True)
        banner_row.pack_start(self.manager_banner_label, True, True, 0)
        self.manager_update_button = Gtk.Button(label=self.tr("btn_update_manager"))
        self.manager_update_button.get_style_context().add_class("suggested-action")
        self.manager_update_button.connect("clicked", self.on_manager_update_clicked)
        banner_row.pack_end(self.manager_update_button, False, False, 0)
        banner_row.show_all()
        self.manager_banner.add(banner_row)
        outer.pack_start(self.manager_banner, False, False, 0)

        self.product_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.pack_start(self.product_list, False, False, 0)
        for product in PRODUCT_ORDER:
            self.product_list.pack_start(
                self.build_product_card(product),
                False,
                False,
                0,
            )

        target_frame = Gtk.Frame()
        target_frame.set_shadow_type(Gtk.ShadowType.NONE)
        target_frame.get_style_context().add_class("target-card")
        target_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        target_content.set_border_width(8)
        target_frame.add(target_content)

        target_heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.target_title_label = Gtk.Label(label=self.tr("section_target"), xalign=0)
        self.target_title_label.get_style_context().add_class("section-label")
        self.target_hint = Gtk.Label(xalign=1)
        self.target_hint.get_style_context().add_class("target-detail")
        target_heading.pack_start(self.target_title_label, True, True, 0)
        target_heading.pack_end(self.target_hint, False, False, 0)
        target_content.pack_start(target_heading, False, False, 0)

        target_options = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.user_radio = Gtk.RadioButton.new_with_label(None, self.tr("target_user"))
        self.system_radio = Gtk.RadioButton.new_with_label_from_widget(
            self.user_radio,
            self.tr("target_system"),
        )
        self.user_radio.connect("toggled", self.on_target_toggled)
        self.system_radio.connect("toggled", self.on_target_toggled)
        user_box, self.user_detail_label = self.target_option(
            self.user_radio, self.tr("target_user_detail"),
        )
        system_box, self.system_detail_label = self.target_option(
            self.system_radio, self.tr("target_system_detail"),
        )
        target_options.pack_start(user_box, True, True, 0)
        target_options.pack_start(system_box, True, True, 0)
        target_content.pack_start(target_options, False, False, 0)
        outer.pack_start(target_frame, False, False, 0)

        action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.action_note = Gtk.Label(xalign=0)
        self.action_note.set_line_wrap(True)
        self.action_note.get_style_context().add_class("target-detail")
        action_row.pack_start(self.action_note, True, True, 0)

        self.all_button = Gtk.Button(label=self.tr("btn_wait_check"))
        self.all_button.get_style_context().add_class("suggested-action")
        self.all_button.connect("clicked", self.on_install_clicked, list(PRODUCT_ORDER))
        action_row.pack_end(self.all_button, False, False, 0)

        self.clean_button = Gtk.Button(label=self.tr("btn_no_previous"))
        self.clean_button.set_tooltip_text(self.tr("tooltip_clean_previous"))
        self.clean_button.connect("clicked", self.on_clean_previous_clicked)
        action_row.pack_end(self.clean_button, False, False, 0)
        outer.pack_start(action_row, False, False, 0)

        status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.activity = Gtk.Spinner()
        self.activity.set_no_show_all(True)
        self.activity.set_visible(False)
        status_row.pack_start(self.activity, False, False, 0)
        self.status_bar = Gtk.Label(label="", xalign=0)
        self.status_bar.set_line_wrap(True)
        self.status_bar.get_style_context().add_class("status-line")
        status_row.pack_start(self.status_bar, True, True, 0)
        outer.pack_start(status_row, False, False, 0)

        self.progress_bar = Gtk.ProgressBar(show_text=True)
        self.progress_bar.set_no_show_all(True)
        self.progress_bar.set_visible(False)
        outer.pack_start(self.progress_bar, False, False, 0)

        self.log_expander = Gtk.Expander(label=self.tr("log_expander"))
        self.log_expander.set_expanded(False)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.set_size_request(-1, 90)
        self.log = Gtk.TextView(editable=False, cursor_visible=False, monospace=True)
        self.log.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.log.set_left_margin(8)
        self.log.set_right_margin(8)
        scroller.add(self.log)
        self.log_expander.add(scroller)
        outer.pack_start(self.log_expander, False, False, 0)

        self.update_target_view()

    def build_product_card(self, product):
        frame = Gtk.Frame()
        frame.set_shadow_type(Gtk.ShadowType.NONE)
        frame.get_style_context().add_class("product-card")
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        content.set_border_width(8)
        frame.add(content)

        heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = Gtk.Image.new_from_icon_name(
            PRODUCT_ICONS[product],
            Gtk.IconSize.DIALOG,
        )
        icon.set_pixel_size(32)
        heading.pack_start(icon, False, False, 0)

        copy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        name = Gtk.Label(label=install.PRODUCTS[product]["name"], xalign=0)
        name.get_style_context().add_class("product-name")
        description = Gtk.Label(label=self.tr(f"product_desc_{product}"), xalign=0)
        description.set_line_wrap(True)
        description.get_style_context().add_class("product-description")
        copy.pack_start(name, False, False, 0)
        copy.pack_start(description, False, False, 0)
        heading.pack_start(copy, True, True, 0)

        status_box, status_icon, status = self.status_badge()
        heading.pack_end(status_box, False, False, 0)
        content.pack_start(heading, False, False, 0)

        versions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        installed_box, installed_caption, installed = self.version_block(self.tr("version_installed"))
        latest_box, latest_caption, latest = self.version_block(self.tr("version_latest"))
        arrow = Gtk.Label(label="→")
        arrow.get_style_context().add_class("version-arrow")
        versions.pack_start(installed_box, False, False, 0)
        versions.pack_start(arrow, False, False, 0)
        versions.pack_start(latest_box, False, False, 0)
        content.pack_start(versions, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        path = Gtk.Label(label=self.tr("path_not_checked"), xalign=0)
        path.set_line_wrap(True)
        path.get_style_context().add_class("version-caption")
        footer.pack_start(path, True, True, 0)
        action = Gtk.Button(label=self.tr("btn_update"))
        action.connect("clicked", self.on_install_clicked, [product])
        footer.pack_end(action, False, False, 0)
        uninstall = Gtk.Button(label=self.tr("btn_uninstall"))
        uninstall.connect("clicked", self.on_uninstall_clicked, [product])
        footer.pack_end(uninstall, False, False, 0)
        content.pack_start(footer, False, False, 0)

        self.rows[product] = {
            "description": description,
            "installed_caption": installed_caption,
            "latest_caption": latest_caption,
            "installed": installed,
            "latest": latest,
            "path": path,
            "status_box": status_box,
            "status_icon": status_icon,
            "status": status,
            "action": action,
            "uninstall": uninstall,
        }
        self.set_row_state(product, "checking")
        return frame

    @staticmethod
    def version_block(caption):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        caption_label = Gtk.Label(label=caption, xalign=0)
        caption_label.get_style_context().add_class("version-caption")
        value = Gtk.Label(label="—", xalign=0)
        value.get_style_context().add_class("version-value")
        box.pack_start(caption_label, False, False, 0)
        box.pack_start(value, False, False, 0)
        return box, caption_label, value

    @staticmethod
    def status_badge():
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        box.get_style_context().add_class("status-badge")
        icon = Gtk.Image()
        icon.set_pixel_size(14)
        label = Gtk.Label()
        box.pack_start(icon, False, False, 0)
        box.pack_start(label, False, False, 0)
        return box, icon, label

    @staticmethod
    def target_option(radio, detail):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.get_style_context().add_class("target-option")
        box.pack_start(radio, False, False, 0)
        detail_label = Gtk.Label(label=detail, xalign=0)
        detail_label.get_style_context().add_class("target-detail")
        box.pack_start(detail_label, False, False, 0)
        return box, detail_label

    @staticmethod
    def manager_image(size):
        icon_file = HERE / "antigravity-manager.svg"
        if icon_file.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(icon_file),
                    size,
                    size,
                    True,
                )
                return Gtk.Image.new_from_pixbuf(pixbuf)
            except GLib.Error:
                pass
        image = Gtk.Image.new_from_icon_name(
            "system-software-install",
            Gtk.IconSize.DIALOG,
        )
        image.set_pixel_size(size)
        return image

    def preferred_install_mode(self):
        # Follow an existing installation when possible. A fresh install keeps
        # the repository's documented system-wide default.
        if any(
            install.installed_version_for_mode(product, True)
            for product in PRODUCT_ORDER
        ):
            return True
        if any(
            install.installed_version_for_mode(product, False)
            for product in PRODUCT_ORDER
        ):
            return False
        return True

    # -- state and presentation -----------------------------------------

    def target_label(self):
        return self.tr("target_label_system") if self.system_mode else self.tr("target_label_user")

    def set_row_state(self, product, state):
        row = self.rows[product]
        label_key, icon_name, css_class = STATUS_META[state]
        row["status"].set_text(self.tr(label_key))
        row["status_icon"].set_from_icon_name(icon_name, Gtk.IconSize.MENU)
        style = row["status_box"].get_style_context()
        for class_name in STATUS_CLASSES:
            style.remove_class(class_name)
        style.add_class("status-badge")
        style.add_class(css_class)

    def classify_product(self, product):
        data = self.results[product]
        data["target"] = install.installed_version_for_mode(product, self.system_mode)
        data["other"] = install.installed_version_for_mode(product, not self.system_mode)
        available = data["available"]
        if available == "unknown":
            state = "unknown"
        elif data["target"] is None:
            state = "missing"
        elif data["target"][0] == available:
            state = "latest"
        else:
            state = "update"
        data["state"] = state

    def render_product(self, product):
        row = self.rows[product]
        data = self.results.get(product)
        if data is None:
            row["installed"].set_text("—")
            row["latest"].set_text("—")
            row["path"].set_text(self.tr("path_not_checked"))
            row["path"].set_tooltip_text(None)
            self.set_row_state(product, "checking")
            return

        available = data["available"]
        target = data["target"]
        other = data["other"]
        row["installed"].set_text(target[0] if target else "—")
        row["latest"].set_text(available if available != "unknown" else self.tr("version_unknown"))

        if target:
            path_text = self.tr("path_installed_at", path=target[1])
            row["path"].set_tooltip_text(str(target[1]))
        elif other:
            path_text = self.tr("path_other_installed", version=other[0])
            row["path"].set_tooltip_text(str(other[1]))
        else:
            path_text = self.tr("path_target", target=self.target_label())
            row["path"].set_tooltip_text(None)
        row["path"].set_text(path_text)

        state = data["state"]
        row["action"].set_label(self.tr("btn_install") if state == "missing" else self.tr("btn_update"))
        self.set_row_state(product, state)

    def update_target_view(self):
        self.target_hint.set_text(
            self.tr("target_hint_system")
            if self.system_mode
            else self.tr("target_hint_user")
        )
        self.action_note.set_text(
            self.tr("action_note", target=self.target_label())
        )
        for product in self.results:
            self.classify_product(product)
            self.render_product(product)
        self.update_summary()
        self.update_action_controls()

    def update_summary(self):
        if not self.check_ready:
            self.summary_count.set_text("—")
            self.summary_detail.set_text(self.tr("summary_checking"))
            return
        installed_count = sum(
            bool(self.results[product]["target"])
            for product in PRODUCT_ORDER
        )
        actionable = self.actionable_products()
        self.summary_count.set_text(
            self.tr("summary_installed_count", installed=installed_count, total=len(PRODUCT_ORDER))
        )
        if actionable:
            self.summary_detail.set_text(self.tr("summary_actionable", count=len(actionable)))
        else:
            self.summary_detail.set_text(self.tr("summary_all_latest"))

    def actionable_products(self):
        if not self.check_ready:
            return []
        return [
            product
            for product in PRODUCT_ORDER
            if self.results.get(product, {}).get("state") in INSTALLABLE_STATES
        ]

    def previous_products(self):
        return [
            product
            for product in PRODUCT_ORDER
            if install.previous_root_for_mode(product, self.system_mode).exists()
        ]

    def update_action_controls(self):
        actionable = set(self.actionable_products())
        previous = self.previous_products()
        if not self.check_ready:
            self.all_button.set_label(self.tr("btn_wait_check"))
        elif not actionable:
            self.all_button.set_label(self.tr("btn_all_latest"))
        else:
            self.all_button.set_label(self.tr("btn_install_update_count", count=len(actionable)))
        self.all_button.set_sensitive(bool(actionable) and not self.busy)
        if hasattr(self, "clean_button"):
            self.clean_button.set_label(
                self.tr("btn_clean_previous_count", count=len(previous))
                if previous
                else self.tr("btn_no_previous")
            )
            self.clean_button.set_sensitive(bool(previous) and not self.busy)
        if hasattr(self, "manager_update_button"):
            self.manager_update_button.set_sensitive(not self.busy)
        for product, row in self.rows.items():
            row["action"].set_sensitive(
                product in actionable and not self.busy
            )
            installed_at_target = bool(
                self.check_ready and self.results.get(product, {}).get("target")
            )
            row["uninstall"].set_sensitive(installed_at_target and not self.busy)

    def set_busy(self, busy, message=""):
        self.busy = busy
        self.refresh_button.set_sensitive(not busy)
        self.user_radio.set_sensitive(not busy)
        self.system_radio.set_sensitive(not busy)
        if busy:
            self.activity.start()
            self.activity.set_visible(True)
        else:
            self.activity.stop()
            self.activity.set_visible(False)
        self.status_bar.set_text(message)
        self.update_action_controls()

    def on_target_toggled(self, button):
        if not button.get_active():
            return
        self.system_mode = button is self.system_radio
        self.update_target_view()
        if self.check_ready and not self.busy:
            self.status_bar.set_text(self.tr("status_switched_target", target=self.target_label()))

    # -- helpers ---------------------------------------------------------

    def append_log(self, text):
        buffer = self.log.get_buffer()
        buffer.insert(buffer.get_end_iter(), text)
        self.log.scroll_to_mark(buffer.get_insert(), 0.0, False, 0.0, 0.0)
        self.log_expander.set_expanded(True)

    def run_in_thread(self, target):
        threading.Thread(target=target, daemon=True).start()

    def stop_progress_pulse(self):
        if self.progress_timer is not None:
            GLib.source_remove(self.progress_timer)
            self.progress_timer = None

    def pulse_progress(self):
        self.progress_bar.pulse()
        return True

    def show_progress(self, text, fraction=None):
        self.progress_bar.set_visible(True)
        self.progress_bar.set_text(text)
        if fraction is None:
            if self.progress_timer is None:
                self.progress_bar.set_fraction(0)
                self.progress_timer = GLib.timeout_add(100, self.pulse_progress)
        else:
            self.stop_progress_pulse()
            self.progress_bar.set_fraction(max(0, min(1, fraction)))

    def handle_install_output(self, line):
        if not line.startswith(install.PROGRESS_PREFIX):
            self.append_log(line)
            return
        try:
            event = json.loads(line[len(install.PROGRESS_PREFIX):])
            product = event["product"]
            name = "Antigravity Manager" if product == "manager" else install.PRODUCTS[product]["name"]
            phase = event["phase"]
            if phase == "download":
                received = max(0, int(event["received"]))
                total = max(0, int(event["total"]))
                size = f"{received / 1048576:.1f} MiB"
                if total:
                    fraction = min(1, received / total)
                    self.show_progress(
                        self.tr(
                            "progress_download_pct",
                            name=name,
                            pct=f"{fraction:.0%}",
                            received=size,
                            total=f"{total / 1048576:.1f} MiB",
                        ),
                        fraction,
                    )
                else:
                    self.show_progress(
                        self.tr("progress_download_unknown", name=name, received=size)
                    )
            else:
                label_key = {
                    "extract": "phase_extract",
                    "copy": "phase_copy",
                    "configure": "phase_configure",
                    "uninstall": "phase_uninstall",
                    "clean": "phase_clean",
                    "done": "phase_done",
                }[phase]
                self.show_progress(f"{name} · {self.tr(label_key)}")
        except (ValueError, TypeError, KeyError):
            self.append_log(line)

    # -- version check ---------------------------------------------------

    def refresh(self):
        if self.busy:
            return
        self.check_ready = False
        self.results = {}
        for product in PRODUCT_ORDER:
            self.set_row_state(product, "checking")
            self.rows[product]["installed"].set_text("—")
            self.rows[product]["latest"].set_text("—")
            self.rows[product]["path"].set_text(self.tr("path_checking"))
        self.update_summary()
        self.set_busy(True, self.tr("status_fetching_page"))
        self.run_in_thread(self._check_worker)

    def _check_worker(self):
        system_mode = self.system_mode
        try:
            page = install.fetch_text(install.DOWNLOAD_PAGE)
            results = {}
            for product in PRODUCT_ORDER:
                available, _url = install.parse_download(page, product)
                results[product] = {
                    "available": available,
                    "target": install.installed_version_for_mode(product, system_mode),
                    "other": install.installed_version_for_mode(product, not system_mode),
                }
        except (Exception, SystemExit) as error:  # noqa: BLE001 - surfaced in the UI
            GLib.idle_add(self._check_failed, str(error))
            return
        try:
            manager_info = install.check_manager_update()
        except Exception:  # noqa: BLE001 - optional self-update check must not fail product checks
            manager_info = None
        GLib.idle_add(self._check_done, results, manager_info)

    def _check_failed(self, message):
        if self.install_progress_active:
            self.show_progress(self.tr("progress_post_install_check_failed"), 0)
            self.install_progress_active = False
        self.check_ready = False
        self.results = {}
        self.append_log(self.tr("log_check_failed", message=message))
        for product in PRODUCT_ORDER:
            self.rows[product]["installed"].set_text("—")
            self.rows[product]["latest"].set_text("—")
            self.rows[product]["path"].set_text(self.tr("path_retry"))
            self.set_row_state(product, "error")
        self.update_summary()
        self.set_busy(False, self.tr("status_check_failed"))

    def _check_done(self, results, manager_info=None):
        after_action = self.install_progress_active
        if after_action:
            self.show_progress(self.tr("progress_post_install_done"), 1)
            self.install_progress_active = False
        self.results = results
        self.manager_update_info = manager_info
        self.check_ready = True
        self.update_target_view()
        self.update_manager_banner()
        actionable = self.actionable_products()
        summary = (
            self.tr("summary_all_latest")
            if not actionable
            else self.tr("summary_actionable", count=len(actionable))
        )
        if after_action:
            # The log ends with "rechecking versions…"; close that line out.
            self.append_log(self.tr("log_check_done", summary=summary))
        self.set_busy(False, summary)

    def update_manager_banner(self):
        if self.manager_updated_pending_restart:
            self.manager_banner_label.set_text(self.tr("banner_restart"))
            self.manager_update_button.set_label(self.tr("btn_restart_manager"))
            self.manager_banner.set_visible(True)
            return
        info = self.manager_update_info or {}
        if info.get("update_available"):
            current = info.get("current", "")
            latest = info.get("latest", "")
            self.manager_banner_label.set_text(
                self.tr("banner_update_available", current=current, latest=latest)
            )
            self.manager_update_button.set_label(self.tr("btn_update_manager_now"))
            self.manager_banner.set_visible(True)
            return
        self.manager_banner.set_visible(False)

    # -- install ---------------------------------------------------------

    def confirm_dialog(self, title, heading, secondary, confirm_label=None):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
        )
        dialog.set_title(title)
        dialog.set_markup(heading)
        dialog.format_secondary_text(secondary)
        dialog.add_button(self.tr("dialog_cancel"), Gtk.ResponseType.CANCEL)
        dialog.add_button(confirm_label or self.tr("dialog_continue"), Gtk.ResponseType.OK)
        response = dialog.run()
        dialog.destroy()
        return response == Gtk.ResponseType.OK

    def confirm_system_action(self, heading, secondary):
        if not self.system_mode:
            return True
        return self.confirm_dialog(self.tr("dialog_title_system_install"), heading, secondary)

    def confirm_system_install(self, products):
        names = self.tr("list_sep").join(install.PRODUCTS[product]["name"] for product in products)
        return self.confirm_system_action(
            self.tr("dialog_heading_install", names=names),
            self.tr("dialog_body_install"),
        )

    def on_uninstall_clicked(self, _button, products):
        if self.busy:
            return
        targets = [
            product
            for product in products
            if self.results.get(product, {}).get("target")
        ]
        if not targets:
            self.status_bar.set_text(self.tr("status_not_installed_target"))
            return
        names = self.tr("list_sep").join(install.PRODUCTS[product]["name"] for product in targets)
        auth_note = self.tr("dialog_auth_note") if self.system_mode else ""
        if not self.confirm_dialog(
            self.tr("dialog_title_uninstall"),
            self.tr("dialog_heading_uninstall", target=self.target_label(), names=names),
            self.tr("dialog_body_uninstall", auth=auth_note),
            confirm_label=self.tr("btn_uninstall"),
        ):
            self.status_bar.set_text(self.tr("status_cancelled_uninstall"))
            return

        command = uninstall_command(targets, self.system_mode)
        self.active_install_kind = "uninstall"
        self.append_log(self.tr("log_start_uninstall", names=names, cmd=shlex.join(command)))
        self.set_busy(True, self.tr("status_uninstalling", names=names))
        self.install_progress_active = True
        self.stop_progress_pulse()
        self.show_progress(
            self.tr("progress_wait_auth") if self.system_mode else self.tr("progress_prepare_uninstall")
        )
        self.run_in_thread(lambda: self._install_worker(command))

    def on_clean_previous_clicked(self, _button):
        if self.busy:
            return
        targets = self.previous_products()
        if not targets:
            self.status_bar.set_text(self.tr("status_no_previous_backups"))
            return
        paths = "\n".join(
            str(install.previous_root_for_mode(product, self.system_mode))
            for product in targets
        )
        auth_note = self.tr("dialog_auth_note_newline") if self.system_mode else ""
        if not self.confirm_dialog(
            self.tr("dialog_title_clean"),
            self.tr("dialog_heading_clean", count=len(targets)),
            self.tr("dialog_body_clean", paths=paths, auth=auth_note),
            confirm_label=self.tr("btn_clean"),
        ):
            self.status_bar.set_text(self.tr("status_cancelled_clean"))
            return

        command = clean_previous_command(targets, self.system_mode)
        self.active_install_kind = "clean"
        self.append_log(self.tr("log_start_clean", cmd=shlex.join(command)))
        self.set_busy(True, self.tr("status_cleaning"))
        self.install_progress_active = True
        self.stop_progress_pulse()
        self.show_progress(
            self.tr("progress_wait_auth") if self.system_mode else self.tr("progress_prepare_clean")
        )
        self.run_in_thread(lambda: self._install_worker(command))

    def restart_manager(self):
        self.stop_progress_pulse()
        os.execv(sys.executable, [sys.executable, str(HERE / "gui.py")])

    def on_manager_update_clicked(self, _button):
        if self.manager_updated_pending_restart:
            self.restart_manager()
            return
        if self.busy:
            return
        if not self.confirm_system_action(
            self.tr("dialog_heading_manager_update"),
            self.tr("dialog_body_manager_update"),
        ):
            self.status_bar.set_text(self.tr("status_cancelled_manager"))
            return

        command = manager_update_command(self.system_mode)
        self.active_install_kind = "manager"
        self.append_log(self.tr("log_start_manager_update", cmd=shlex.join(command)))
        self.set_busy(True, self.tr("status_updating_manager"))
        self.install_progress_active = True
        self.stop_progress_pulse()
        self.show_progress(
            self.tr("progress_wait_auth") if self.system_mode else self.tr("progress_prepare_manager")
        )
        self.run_in_thread(lambda: self._install_worker(command))

    def on_install_clicked(self, _button, products):
        if self.busy:
            return
        targets = [
            product
            for product in products
            if self.results.get(product, {}).get("state") in INSTALLABLE_STATES
        ]
        if not targets:
            self.status_bar.set_text(self.tr("status_nothing_to_install"))
            return
        if not self.confirm_system_install(targets):
            self.status_bar.set_text(self.tr("status_cancelled_install"))
            return

        command = install_command(targets, self.system_mode)
        self.active_install_kind = "products"
        names = self.tr("list_sep").join(install.PRODUCTS[product]["name"] for product in targets)
        self.append_log(self.tr("log_start_install", names=names, cmd=shlex.join(command)))
        self.set_busy(True, self.tr("status_installing", names=names))
        self.install_progress_active = True
        self.stop_progress_pulse()
        self.show_progress(
            self.tr("progress_wait_auth") if self.system_mode else self.tr("progress_prepare_install")
        )
        self.run_in_thread(lambda: self._install_worker(command))

    def _install_worker(self, command):
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except OSError as error:
            GLib.idle_add(self._install_done, 127, str(error))
            return
        for line in process.stdout or ():
            GLib.idle_add(self.handle_install_output, line)
        process.wait()
        GLib.idle_add(self._install_done, process.returncode, "")

    def _install_done(self, returncode, error):
        kind = getattr(self, "active_install_kind", "products")
        self.active_install_kind = "products"
        if error:
            self.append_log(self.tr("log_exec_error", error=error))
        if returncode == 0:
            if kind == "manager":
                self.manager_updated_pending_restart = True
                self.append_log(self.tr("log_manager_updated"))
                progress_msg = self.tr("progress_update_done")
            elif kind == "uninstall":
                self.append_log(self.tr("log_uninstall_done"))
                progress_msg = self.tr("progress_uninstall_done")
            elif kind == "clean":
                self.append_log(self.tr("log_clean_done"))
                progress_msg = self.tr("progress_clean_done")
            else:
                self.append_log(self.tr("log_install_done"))
                progress_msg = self.tr("progress_install_done")
            self.show_progress(progress_msg)
            # Hand off from installation to refresh(), which ignores busy requests.
            self.set_busy(False)
            self.refresh()
            return
        action_key = {
            "manager": "action_label_manager",
            "uninstall": "action_label_uninstall",
            "clean": "action_label_clean",
        }.get(kind, "action_label_install")
        action_label = self.tr(action_key)
        if returncode == 126:
            message = self.tr("err_auth_cancelled", action=action_label)
        elif returncode == 127 and error:
            message = self.tr("err_installer_not_found", error=error)
        else:
            message = self.tr("err_action_failed", action=action_label, code=returncode)
        self.append_log(message + "\n")
        self.show_progress(message, 0)
        self.install_progress_active = False
        self.set_busy(False, message)


def main():
    if not (HERE / "install.py").exists():
        raise SystemExit(f"install.py not found next to gui.py: {HERE / 'install.py'}")
    # Match the desktop file on Wayland and the window class on X11.
    GLib.set_prgname("antigravity-manager")
    GLib.set_application_name("Antigravity Manager")
    Gdk.set_program_class("antigravity-manager")
    window = ManagerWindow()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
