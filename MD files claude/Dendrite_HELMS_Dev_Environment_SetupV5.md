# Dendrite HELMS
## Harness, Electrical Logic Manager and Simulations
### Development Environment Setup Guide

---

## The Strategy — One Codebase, Two Machines

The approach is:
- **Git** for version control and syncing between machines — the single source of truth
- **GitHub** as the remote repository — your code lives there, both machines pull from and push to it
- **Python virtual environment** on each machine — isolated, reproducible dependencies
- **Neovim + LazyVim** as the editor — fast, fully keyboard-driven, identical experience on both platforms
- **LazyGit** for Git management without leaving the editor

---

## Step 1 — Install Git

### Windows
Download and install from https://git-scm.com/download/win

During installation:
- Choose "Git from the command line and also from 3rd-party software"
- Choose "Override the default branch name for new repositories" and set it to `main`
- All other defaults are fine

Verify in PowerShell:
```powershell
git --version
```

### macOS
Git comes pre-installed. Verify in Terminal:
```bash
git --version
```
If prompted to install Xcode Command Line Tools, accept and install. Then run the version check again.

Configure your identity on both machines:
```bash
git config --global user.name "Your Name"
git config --global user.email "your@email.com"
```

---

## Step 2 — Install Python

You need Python 3.12. Do NOT use 3.13 yet — PySide6 compatibility is still catching up.

### Windows
Download Python 3.12 from https://www.python.org/downloads/

During installation:
- **Check "Add Python to PATH"** — critical, do not skip this
- Choose "Customize installation"
- Ensure pip is checked

Verify in PowerShell:
```powershell
python --version
pip --version
```

### macOS
The system Python should not be used for development. Install via Homebrew.

First install Homebrew if not already installed:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Then install Python:
```bash
brew install python@3.12
```

Verify:
```bash
python3.12 --version
pip3.12 --version
```

On macOS always use `python3` or `python3.12` rather than `python` to avoid accidentally invoking the system Python.

---

## Step 3 — Install Neovim and Prerequisites

Neovim requires a few supporting tools that must be installed before setting up the editor.

### 3.1 — Install Neovim

**Windows:**
```powershell
winget install Neovim.Neovim
```

**macOS:**
```bash
brew install neovim
```

Verify on both:
```bash
nvim --version
```

### 3.2 — Install Node.js
Required by language server integrations.

**Windows:**
```powershell
winget install OpenJS.NodeJS
```

**macOS:**
```bash
brew install node
```

### 3.3 — Install ripgrep
Fast project-wide text search used by the file finder inside Neovim.

**Windows:**
```powershell
winget install BurntSushi.ripgrep.MSVC
```

**macOS:**
```bash
brew install ripgrep
```

### 3.4 — Install fd
Fast file finder used by Neovim's fuzzy finder.

**Windows:**
```powershell
winget install sharkdp.fd
```

**macOS:**
```bash
brew install fd
```

### 3.5 — Install LazyGit
Terminal UI for Git — integrates directly into Neovim.

**Windows:**
```powershell
winget install JesseDuffield.lazygit
```

**macOS:**
```bash
brew install lazygit
```

### 3.6 — Install a Nerd Font
Neovim uses icons that require a patched font. Download and install **JetBrainsMono Nerd Font** from:
https://www.nerdfonts.com/font-downloads

After installing, set your terminal to use it:
- **Windows Terminal:** Settings → your profile → Appearance → Font face → `JetBrainsMono Nerd Font`
- **macOS Terminal:** Preferences → Profiles → Text → Font → `JetBrainsMono Nerd Font`
- **iTerm2:** Preferences → Profiles → Text → Font → `JetBrainsMono Nerd Font`

---

## Step 4 — Install LazyVim

LazyVim is a pre-built Neovim configuration with everything needed for Python development built in. It uses `lazy.nvim` as the plugin manager and includes LSP support, fuzzy finding, file explorer, and Git integration out of the box.

### macOS
```bash
# Backup any existing Neovim config
mv ~/.config/nvim ~/.config/nvim.bak 2>/dev/null

# Clone the LazyVim starter config
git clone https://github.com/LazyVim/starter ~/.config/nvim

# Remove the .git folder — this config is now yours to manage
rm -rf ~/.config/nvim/.git
```

### Windows (PowerShell)
```powershell
# Backup any existing Neovim config
Move-Item $env:LOCALAPPDATA\nvim $env:LOCALAPPDATA\nvim.bak -ErrorAction SilentlyContinue

# Clone the LazyVim starter config
git clone https://github.com/LazyVim/starter $env:LOCALAPPDATA\nvim

# Remove the .git folder
Remove-Item $env:LOCALAPPDATA\nvim\.git -Recurse -Force
```

Launch Neovim — LazyVim will install all plugins automatically on first launch:
```bash
nvim
```

Wait for all plugins to finish installing. This takes 1–2 minutes. Once complete, quit with `:q` and relaunch to confirm everything loaded cleanly.

---

## Step 5 — Configure Neovim for Python

### 5.1 — Install Pyright and Ruff via Mason

Pyright is the Python language server (IntelliSense, type checking, go-to-definition). Ruff is the linter and formatter. Both are installed through Mason — the tool manager built into LazyVim.

Open Neovim and run:
```
:MasonInstall pyright
:MasonInstall ruff
```

### 5.2 — Create the Python Plugin Config

Create a Python configuration file for LazyVim that configures Pyright correctly.

**macOS** — create `~/.config/nvim/lua/plugins/python.lua`

**Windows** — create `%LOCALAPPDATA%\nvim\lua\plugins\python.lua`

Contents:
```lua
return {
  {
    "neovim/nvim-lspconfig",
    opts = {
      servers = {
        pyright = {
          settings = {
            python = {
              analysis = {
                autoSearchPaths = true,
                useLibraryCodeForTypes = true,
                diagnosticMode = "workspace",
              },
            },
          },
        },
      },
    },
  },
}
```

Restart Neovim after saving this file.

---

## Step 6 — Create the GitHub Repository

Go to https://github.com and create a new repository:
- Name: `dendrite-helms`
- Visibility: **Private** — this is proprietary work
- Initialize with a README: Yes
- Add .gitignore: Python
- License: None (private project)

---

## Step 7 — Set Up the Project on Your First Machine

Choose whichever machine you are on right now. We will replicate to the second machine in Step 9.

### Clone the repository

**Windows (PowerShell):**
```powershell
cd C:\Users\YourName\Documents
git clone https://github.com/yourusername/dendrite-helms.git
cd dendrite-helms
```

**macOS (Terminal):**
```bash
cd ~/Documents
git clone https://github.com/yourusername/dendrite-helms.git
cd dendrite-helms
```

### Create the project folder structure

```
dendrite-helms/
├── app/                    ← main application code
│   ├── __init__.py
│   ├── main.py             ← application entry point
│   ├── windows/            ← Project Window, Database Editor, Navigator
│   ├── canvas/             ← QGraphicsScene and drawing tools
│   ├── database/           ← SQLite schema and queries
│   ├── models/             ← data models
│   └── utils/              ← shared utilities
├── resources/              ← icons, DXF templates, default symbols
├── tests/                  ← test suite
├── docs/                   ← documentation
├── requirements.txt        ← Python dependencies
├── .gitignore
└── README.md
```

Create this structure:

**Windows (PowerShell):**
```powershell
mkdir app, app\windows, app\canvas, app\database, app\models, app\utils
mkdir resources, tests, docs
New-Item app\__init__.py, app\main.py -ItemType File
```

**macOS (Terminal):**
```bash
mkdir -p app/{windows,canvas,database,models,utils} resources tests docs
touch app/__init__.py app/main.py
```

### Create the virtual environment

**Windows:**
```powershell
python -m venv venv
venv\Scripts\activate
```

You will see `(venv)` at the start of your prompt when the environment is active.

**macOS:**
```bash
python3.12 -m venv venv
source venv/bin/activate
```

### Install dependencies

With the virtual environment active:
```bash
pip install PySide6
pip install ezdxf
pip install openpyxl
pip install reportlab
pip install pytest
```

### Save dependencies to requirements.txt

```bash
pip freeze > requirements.txt
```

### Create the .gitignore

The Python .gitignore from GitHub already covers most things. Add these lines to it:

```
# Virtual environment — never committed, recreated per machine
venv/

# Dendrite HELMS project files — not source code
*.db
*.sqlite
*.dhelms

# Python cache
__pycache__/
*.pyc
*.pyo

# macOS
.DS_Store

# Windows
Thumbs.db
```

Note: Dendrite HELMS project files use the extension `.dhelms`.

### Create a minimal main.py to verify everything works

```python
import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QLabel
from PySide6.QtCore import Qt

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dendrite HELMS — Harness, Electrical Logic Manager and Simulations")
        self.setMinimumSize(1280, 800)
        label = QLabel("Dendrite HELMS is starting up...")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCentralWidget(label)

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
```

### Run the app to verify PySide6

Always activate the virtual environment first:

**Windows:**
```powershell
venv\Scripts\activate
python app/main.py
```

**macOS:**
```bash
source venv/bin/activate
python3.12 app/main.py
```

A window should appear with the title **"Dendrite HELMS — Harness, Electrical Logic Manager and Simulations"**. This confirms PySide6 is installed and working correctly.

### Open the project in Neovim

Always activate the venv before launching Neovim — Pyright detects the active virtual environment automatically and uses it for IntelliSense.

**Windows:**
```powershell
venv\Scripts\activate
nvim .
```

**macOS:**
```bash
source venv/bin/activate
nvim .
```

### Commit and push everything

```bash
git add .
git commit -m "Phase 1 — initial project structure and environment setup"
git push origin main
```

---

## Step 8 — Sync Your Neovim Config Between Machines

Your Neovim config lives outside the Dendrite HELMS repository. Put it in its own separate private GitHub repository so both machines stay identical.

**macOS:**
```bash
cd ~/.config/nvim
git init
git add .
git commit -m "Initial Neovim config"
# Create a private repo called 'nvim-config' on GitHub, then:
git remote add origin https://github.com/yourusername/nvim-config.git
git push -u origin main
```

**Windows (PowerShell):**
```powershell
cd $env:LOCALAPPDATA\nvim
git init
git add .
git commit -m "Initial Neovim config"
git remote add origin https://github.com/yourusername/nvim-config.git
git push -u origin main
```

Any time you adjust your Neovim config — install a new plugin, change a keybinding — commit and push the `nvim-config` repo, then pull it on the other machine.

---

## Step 9 — Set Up the Second Machine

On the second machine, after completing Steps 1–5 (Git, Python, Neovim, prerequisites, LazyVim, Python config):

### Clone the Neovim config

**macOS:**
```bash
git clone https://github.com/yourusername/nvim-config.git ~/.config/nvim
nvim   # plugins install automatically on first launch
```

**Windows:**
```powershell
git clone https://github.com/yourusername/nvim-config.git $env:LOCALAPPDATA\nvim
nvim   # plugins install automatically on first launch
```

Then install language servers inside Neovim:
```
:MasonInstall pyright
:MasonInstall ruff
```

### Clone the Dendrite HELMS repository

**Windows:**
```powershell
cd C:\Users\YourName\Documents
git clone https://github.com/yourusername/dendrite-helms.git
cd dendrite-helms
```

**macOS:**
```bash
cd ~/Documents
git clone https://github.com/yourusername/dendrite-helms.git
cd dendrite-helms
```

### Create and activate virtual environment

**Windows:**
```powershell
python -m venv venv
venv\Scripts\activate
```

**macOS:**
```bash
python3.12 -m venv venv
source venv/bin/activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Verify it works

**Windows:**
```powershell
python app/main.py
```

**macOS:**
```bash
python3.12 app/main.py
```

The Dendrite HELMS window should appear. Both machines are now identical.

---

## Step 10 — Daily Workflow Between Machines

**Before leaving a machine — push your work:**
```bash
git add .
git commit -m "Brief description of what you worked on"
git push origin main
```

**When arriving at the other machine — pull latest work:**
```bash
git pull origin main
```

**When you install a new Python package:**
```bash
pip install package-name
pip freeze > requirements.txt
git add requirements.txt
git commit -m "Add package-name dependency"
git push
```

Then on the other machine:
```bash
git pull
pip install -r requirements.txt
```

**When you change your Neovim config:**
```bash
# macOS
cd ~/.config/nvim && git add . && git commit -m "Config update" && git push

# Windows
cd $env:LOCALAPPDATA\nvim
git add . && git commit -m "Config update" && git push
```

Then on the other machine:
```bash
# macOS
cd ~/.config/nvim && git pull

# Windows
cd $env:LOCALAPPDATA\nvim && git pull
```

---

## Step 11 — Branching Strategy

- `main` — always working, always runnable. Only commit things that work.
- `dev` — active development. Work here, merge to main at phase milestones.

Create the dev branch:
```bash
git checkout -b dev
git push origin dev
```

Merge to main when a phase is complete and tested:
```bash
git checkout main
git merge dev
git push origin main
git checkout dev
```

---

## Essential Neovim Keybindings for This Workflow

LazyVim uses **Space** as the leader key.

### File Navigation
| Keybinding | Action |
|---|---|
| `Space + Space` | Find file in project (fuzzy finder) |
| `Space + f + f` | Find file |
| `Space + f + r` | Recent files |
| `Space + e` | Toggle file explorer (Neo-tree) |
| `Ctrl + h/j/k/l` | Move between split windows |

### Code Intelligence
| Keybinding | Action |
|---|---|
| `g + d` | Go to definition |
| `g + r` | Go to references |
| `g + i` | Go to implementation |
| `K` | Show hover documentation |
| `Space + c + a` | Code actions (auto-fix, imports) |
| `Space + c + r` | Rename symbol across project |
| `[ + d` / `] + d` | Previous / next diagnostic |

### Search
| Keybinding | Action |
|---|---|
| `Space + /` | Search in current file |
| `Space + s + g` | Search across whole project (ripgrep) |
| `Space + s + s` | Search symbols in file |

### Git (LazyGit)
| Keybinding | Action |
|---|---|
| `Space + g + g` | Open LazyGit (stage, commit, push, pull — all here) |
| `Space + g + b` | Git blame current line |

### Running Dendrite HELMS
Open the integrated terminal inside Neovim with `Ctrl + /`, then:

**macOS:**
```bash
source venv/bin/activate && python3.12 app/main.py
```

**Windows:**
```powershell
venv\Scripts\activate && python app/main.py
```

---

## Setup Checklist

### Both Machines
- [ ] Git installed and configured with name and email
- [ ] Python 3.12 installed
- [ ] Node.js installed
- [ ] ripgrep installed
- [ ] fd installed
- [ ] LazyGit installed
- [ ] JetBrainsMono Nerd Font installed and set in terminal
- [ ] Neovim installed (latest stable)
- [ ] LazyVim installed and all plugins loaded
- [ ] Pyright installed via Mason (`:MasonInstall pyright`)
- [ ] Ruff installed via Mason (`:MasonInstall ruff`)
- [ ] `lua/plugins/python.lua` config file created
- [ ] Neovim config in its own Git repository (`nvim-config`)
- [ ] Repository `dendrite-helms` cloned from GitHub
- [ ] Virtual environment created inside project folder (`venv/`)
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Venv activated before launching Neovim
- [ ] `python app/main.py` runs and shows Dendrite HELMS window
- [ ] Pyright IntelliSense working — hover over a PySide6 import and press `K`

---

## Quick Reference Card

| Task | Windows | macOS |
|---|---|---|
| Activate venv | `venv\Scripts\activate` | `source venv/bin/activate` |
| Open project | `nvim .` (venv active) | `nvim .` (venv active) |
| Run app | `python app/main.py` | `python3.12 app/main.py` |
| Pull latest code | `git pull origin main` | Same |
| Push work | `git add . && git commit -m "..." && git push` | Same |
| Install new package | `pip install X && pip freeze > requirements.txt` | Same |
| Update nvim config | `cd %LOCALAPPDATA%\nvim && git pull` | `cd ~/.config/nvim && git pull` |
| Switch to dev branch | `git checkout dev` | Same |
| Merge to main | `git checkout main && git merge dev && git push` | Same |
| Open LazyGit | `Space + g + g` (inside Neovim) | Same |

---

*Dendrite HELMS — Harness, Electrical Logic Manager and Simulations*
*Development Environment Setup Guide (Neovim) — March 2026*
