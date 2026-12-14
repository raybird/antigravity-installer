# Antigravity Installer

<img src="./antigravity-manager.svg" alt="Antigravity Manager — a blue-violet arch with an upward arrow" width="128" height="128">

Small installer for Google Antigravity on Linux x64. It reads the current official download page, resolves the latest Linux x64 tarballs, and installs one or both products:

- `app`: Antigravity 2.0 desktop app
- `ide`: Antigravity IDE

Google ships these as bare tarballs, so everything a package manager would normally do has to be done here: desktop entries, icons, `PATH` commands, the Electron sandbox bit, and atomic-enough replacement on update.

This script was created because the legacy APT package named `antigravity` can lag behind the new Antigravity 2.0 product split and can conflict with the new `antigravity` command.

Three ways to drive it:

| | |
|---|---|
| [One-line install](#quick-install) | `curl … \| sudo sh`, no clone needed |
| [CLI](#usage) | `./install.py ide app`, plus `--check`, `--force`, `--clean-previous`, and `--uninstall` |
| [GUI](#gui) | version table, one-click update, uninstall, and `.previous` backup cleanup |

See also [`INSTALLATION.md`](./INSTALLATION.md) for the redacted OS, runtime, version, and install state captured during setup, [`INSTALL_NOTES.md`](./INSTALL_NOTES.md) for the installation narrative and troubleshooting history, and [`KNOWN_ISSUES.md`](./KNOWN_ISSUES.md) for current Linux-specific issues and workarounds.

## Current Machine Layout

On this machine, the preferred installation is system-wide:

- Antigravity app: `/opt/antigravity/Antigravity-x64`
- Antigravity IDE: `/opt/antigravity-ide/Antigravity-IDE`
- Command wrappers: `/usr/local/bin/antigravity`, `/usr/local/bin/antigravity-ide`
- Desktop entries: `/usr/share/applications/antigravity.desktop`, `/usr/share/applications/antigravity-ide.desktop`
- Icons: `/usr/share/icons/hicolor/512x512/apps/`

With `--install-gui` there is also:

- Manager scripts and icon: `/usr/local/share/antigravity-installer/`
- Manager command: `/usr/local/bin/antigravity-manager`
- Manager desktop entry: `/usr/share/applications/antigravity-manager.desktop`
- Manager icon: `/usr/share/icons/hicolor/scalable/apps/antigravity-manager.svg`

The installer also sets Electron `chrome-sandbox` to root-owned `4755` during system install. Command wrappers launch with `--ozone-platform=x11` to avoid GNOME Wayland/Vulkan startup issues observed on Ubuntu 24.04. The IDE wrapper calls the official `bin/antigravity-ide` CLI so `antigravity-ide .` returns control to the terminal after handing the request to the IDE.

## Requirements

- Ubuntu or another glibc-based Linux distribution
- x86_64 CPU
- Python 3.10+, standard library only
- Network access to `https://antigravity.google/download`
- `sudo` for system-wide install
- `curl` or `wget` for the one-line install
- PyGObject and GTK 3 for the GUI only, which Ubuntu GNOME already has

## Quick Install

No clone required. `install.sh` fetches `install.py` and runs it:

```bash
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh | sudo sh
```

That installs both products system-wide. Running as root selects the system install; without root the install is user-local, so the same line without `sudo` installs under `~/.local`.

Arguments after `-s --` go straight to `install.py`:

```bash
BOOTSTRAP=https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh

curl -fsSL $BOOTSTRAP | sh -s -- --check ide app    # report versions, no sudo
curl -fsSL $BOOTSTRAP | sudo sh -s -- ide           # IDE only
curl -fsSL $BOOTSTRAP | sudo sh -s -- --force ide   # repair a damaged install
curl -fsSL $BOOTSTRAP | sudo sh -s -- --clean-previous        # remove .previous backups
curl -fsSL $BOOTSTRAP | sudo sh -s -- --uninstall ide app     # uninstall products
```

`main` moves whenever this repo changes, so the one-line install runs whatever it holds at that moment. To run a fixed revision instead, pin the ref in both the URL and the environment, so `install.sh` fetches `install.py` from the same revision it came from:

```bash
REF=v1.5.0   # any tag or commit SHA in this repo
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/$REF/install.sh \
  | sudo env ANTIGRAVITY_INSTALLER_REF=$REF sh
```

Piping a remote script into a root shell runs whatever that URL currently serves. Read it first if that matters to you:

```bash
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh | less
```

Run `--check` without `sudo`. Under `sudo` the fallback lookup uses root's home, so a user-local install is not found.

## GUI

`gui.py` is a small GTK window that shows the installed and available version of each product and lets you install, update, uninstall, or clean up `.previous` backups:

```bash
cd ~/antigravity-installer
./gui.py
```

Every version it reports comes from `install.py`, so the GUI and `--check` can never disagree. Choose *System-wide* (*系統範圍*) to install under `/opt` through `pkexec` and the usual desktop authorisation dialog, or choose *Current user only* (*僅目前使用者*) to install under `~/.local` with no prompt. The manager follows an existing installation location when it opens, and installer output is available in the expandable log.

The interface supports Traditional Chinese (`zh-TW`) and English (`en`). It follows the system locale by default, can be switched live from the language menu in the header bar (saved to `~/.config/antigravity-manager/config.json`), and accepts `ANTIGRAVITY_LANG=en` or `ANTIGRAVITY_LANG=zh-TW` as an override.

The progress bar shows each product's download percentage and transferred size. When the server does not report a file size, or while extracting and installing, it shows an animated indicator with the current stage. It stays visible through the final version check and reports completion or failure.

`--install-gui` installs it properly, with a launcher command and an application-menu entry, so no clone has to stay on disk:

```bash
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh \
  | sudo sh -s -- --install-gui
```

It can be combined with products, so this installs everything in one line:

```bash
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh \
  | sudo sh -s -- ide app --install-gui
```

That writes:

- `/usr/local/share/antigravity-installer/{gui.py,install.py,antigravity-manager.svg}` — the GUI, the installer it drives, and the window icon
- `/usr/local/bin/antigravity-manager` — launcher command
- `/usr/share/applications/antigravity-manager.desktop` — application-menu entry
- `/usr/share/icons/hicolor/scalable/apps/antigravity-manager.svg` — menu icon

`antigravity-manager.svg` is this repo's own icon: a blue-violet arch with an upward arrow formed by the space inside it, combining Antigravity's silhouette with the manager's upgrade function. Its distinct appearance helps distinguish the manager from the products in the application menu. If it is missing, the desktop entry falls back to the stock `system-software-install` icon.

Without root the same paths move under `~/.local`. The copies are a snapshot; re-run `--install-gui` to refresh them.

### Updating the manager

Updating App or IDE from the manager does not update the manager itself. When a newer manager release is available, the GUI shows an update banner with a one-click update button (and restarts into the updated version once finished).

You can also update directly with one command, without keeping a local clone:

```bash
# Update only the system-wide manager
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh \
  | sudo sh -s -- --install-gui

# Update App, IDE, and the system-wide manager together
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh \
  | sudo sh -s -- ide app --install-gui

# Update only a user-local manager (~/.local, no sudo)
curl -fsSL https://raw.githubusercontent.com/raybird/antigravity-installer/main/install.sh \
  | sh -s -- --install-gui
```

From an updated local clone, run:

```bash
# System-wide manager
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --install-gui

# Or let install.py fetch the latest manager files itself
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --update-manager
```

For a user-local manager from a clone, run `./install.py --install-gui` (or `./install.py --update-manager`) without `sudo`.

When running `install.py` directly, `sudo` alone does not select system mode: without `ANTIGRAVITY_INSTALL_MODE=system`, it uses the invoking user's home, which under `sudo` may be root's home. The `install.sh` bootstrap selects the mode automatically.

Close and reopen the manager after updating (or click the restart button in the GUI). If the dock still shows a generic gear or `gui.py`, see [manager icon troubleshooting](./KNOWN_ISSUES.md#manager-shows-a-gear-icon-or-guipy).

### Runtime requirements

It needs PyGObject and GTK 3, which Ubuntu GNOME already has, plus `pkexec` for system installs. `--install-gui` checks for both and warns without failing, since the packages can be added afterwards:

```text
Installed Antigravity Manager at /usr/local/bin/antigravity-manager
Warning: PyGObject with GTK 3 is missing, so the GUI will not start. On Ubuntu: sudo apt install python3-gi gir1.2-gtk-3.0
Warning: pkexec is missing, so the GUI cannot run a system install. On Ubuntu: sudo apt install policykit-1
```

A minimal or server install, or a non-GNOME desktop, is where these are most likely to be absent.

PyGObject belongs to the system Python, so `gui.py` re-execs itself under `/usr/bin/python3` when the interpreter it was started with cannot import `gi`. That makes it work unchanged under pyenv, asdf, or a virtualenv.

## Usage

Install both the IDE and the Antigravity 2.0 app system-wide:

```bash
cd ~/antigravity-installer
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py ide app
```

Install only the IDE:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py ide
```

Install only the Antigravity 2.0 app:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py app
```

Install the products and the manager GUI together:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py ide app --install-gui
```

User-local install is also supported when sudo is unavailable:

```bash
cd ~/antigravity-installer
./install.py ide app
```

User-local install writes to:

- `~/.local/opt/antigravity*`
- `~/.local/bin/antigravity*`
- `~/.local/share/applications/`
- `~/.local/share/icons/`

Make sure `~/.local/bin` appears before `/usr/bin` in `PATH` if a legacy APT package is still installed.

## Checking for Updates

`--check` compares the installed versions against the official download page and exits without downloading anything. It needs no `sudo` and no `ANTIGRAVITY_INSTALL_MODE`, because it looks in both the system and user-local install roots:

```bash
cd ~/antigravity-installer
./install.py --check ide app
```

```text
Antigravity IDE: installed 2.5.2 at /opt/antigravity-ide, available 2.5.2 (up to date)
Antigravity: installed 2.8.0 at /opt/antigravity, available 2.8.0 (up to date)
```

The exit status is `0` when everything is current and `1` when any product is missing or out of date, so it can drive a scheduled check:

```bash
./install.py --check ide app || notify-send 'Antigravity update available'
```

Versions come from the `.userlocal-version` file this installer writes into each install root. A product installed by other means has no marker and is reported as not installed.

## Updating

Run the same install command again. A product whose installed version already matches the official one is skipped without downloading, so this is cheap to run whenever:

```text
Antigravity IDE 2.5.2 is already installed at /opt/antigravity-ide; use --force to reinstall
```

Otherwise the installer downloads the current official tarball and replaces the install root atomically enough for normal desktop use:

```bash
cd ~/antigravity-installer
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py ide app
```

Quit a running app or IDE before updating it, and do not run the update from a terminal hosted inside the IDE being replaced. The install root is swapped underneath the running process, so anything it loads lazily afterwards resolves to the new version.

To update only the IDE:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py ide
```

To update only the Antigravity 2.0 app:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py app
```

When replacing an existing install, the previous install root is moved to a `.previous` sibling, for example:

- `/opt/antigravity.previous`
- `/opt/antigravity-ide.previous`

After confirming the new version works, remove old install roots with `--clean-previous` (or the **清理舊版備份** button in the GUI):

```bash
# Clean all .previous directories (system-wide)
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --clean-previous

# Clean only one product's .previous directory
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --clean-previous ide

# User-local install (no sudo)
./install.py --clean-previous
```

## Repairing an Install

Because a matching version is skipped, reinstalling a damaged install needs `--force`:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --force ide
```

The version comparison only looks at the install root the run would write to, so a user-local install never causes a system install to be skipped, or the other way round.

## Overriding the Download URL

Each product accepts an environment variable holding an explicit Linux x64 tarball URL:

- `ANTIGRAVITY_APP_URL` for `app`
- `ANTIGRAVITY_IDE_URL` for `ide`

Use it when the download page points at an older tarball than the releases page, or when the page layout changes and the installer can no longer find the links:

```bash
sudo env ANTIGRAVITY_INSTALL_MODE=system \
  ANTIGRAVITY_IDE_URL='https://edgedl.me.gvt1.com/edgedl/release2/j0qc3/antigravity/stable/2.5.2-6697361355964416/linux-x64/Antigravity%20IDE.tar.gz' \
  ./install.py ide
```

When every requested product has an override set, the installer skips the download page entirely, so an override still works if that page cannot be parsed. A URL that does not contain the product's expected `linux-x64` tail is rejected before anything is downloaded.

## Verify

Check command wrappers:

```bash
which antigravity
which antigravity-ide
ls -l /usr/local/bin/antigravity /usr/local/bin/antigravity-ide
head -5 /usr/local/bin/antigravity /usr/local/bin/antigravity-ide
```

Check sandbox permissions:

```bash
ls -l /opt/antigravity/Antigravity-x64/chrome-sandbox
ls -l /opt/antigravity-ide/Antigravity-IDE/chrome-sandbox
```

Expected mode for system install is `-rwsr-xr-x` with owner `root root`.

Launch from terminal:

```bash
antigravity
antigravity-ide
```

For foreground debugging logs:

```bash
ANTIGRAVITY_FOREGROUND=1 antigravity --enable-logging=stderr --v=0
```

## User Data and Backups

The installer does not delete user data. Existing settings, sessions, browser profile data, and migration state may live under paths such as:

- `~/.config/Antigravity`
- `~/.cache/antigravity`
- `~/.gemini/antigravity`
- `~/.gemini/antigravity-cli`
- `~/.gemini/antigravity-browser-profile`
- `~/.antigravity-ide`

Before the first install on this machine, a backup was created at:

```text
<HOME>/antigravity-backups/antigravity-userdata-<BACKUP_TIMESTAMP>.tar.gz
```

Keep that backup until old conversations, projects, browser allowlists, auth state, and IDE settings are confirmed in the new versions.

## Legacy APT Package

The legacy package can be checked with:

```bash
apt-cache policy antigravity
```

If it is installed and you plan to use the new Antigravity 2.0 app as `antigravity`, remove the legacy package without purging user data:

```bash
sudo apt remove antigravity
```

Avoid `purge` unless you have reviewed what package-owned config files it would remove.

## Uninstall

Use `--uninstall` (and optionally `--uninstall-gui`) to remove files created by this installer, or click **移除** on a product card in the GUI:

```bash
# Remove both products and the GUI (system-wide)
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --uninstall ide app --uninstall-gui

# Remove only one product (system-wide)
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --uninstall ide

# Remove only the GUI (system-wide)
sudo env ANTIGRAVITY_INSTALL_MODE=system ./install.py --uninstall-gui

# User-local install (no sudo)
./install.py --uninstall ide app --uninstall-gui
```

Removing a product also removes its `.previous` backup directory, wrapper command, desktop entry, and icon, and refreshes desktop caches. It does not remove user data under `~/.config`, `~/.cache`, `~/.gemini`, or `~/.antigravity-ide`.

If you no longer have a clone, you can also run the same flags through `install.sh` or remove the paths manually:

```bash
sudo rm -rf /opt/antigravity /opt/antigravity.previous \
  /opt/antigravity-ide /opt/antigravity-ide.previous \
  /usr/local/bin/antigravity /usr/local/bin/antigravity-ide \
  /usr/share/applications/antigravity.desktop \
  /usr/share/applications/antigravity-ide.desktop \
  /usr/share/icons/hicolor/512x512/apps/antigravity.png \
  /usr/share/icons/hicolor/512x512/apps/antigravity-ide.png
```

If the GUI was installed with `--install-gui`, remove it too:

```bash
sudo rm -rf /usr/local/share/antigravity-installer \
  /usr/local/bin/antigravity-manager \
  /usr/share/applications/antigravity-manager.desktop \
  /usr/share/icons/hicolor/scalable/apps/antigravity-manager.svg
```
