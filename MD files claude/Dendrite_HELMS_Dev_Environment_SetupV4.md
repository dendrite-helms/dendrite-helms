# Dendrite HELMS
## Harness, Electrical Logic Manager and Simulations
### Development Environment Setup Guide

---

## The Strategy — One Codebase, Two Machines

The approach is:
- **Git** for version control and syncing between machines — the single source of truth
- **GitHub** (or GitLab/Bitbucket) as the remote repository — your code lives there, both machines pull from and push to it
- **Python virtual environment** on each machine — isolated, reproducible dependencies
- **VS Code** as the IDE — free, excellent Python support, identical experience on both platforms

---

## Step 1 — Install Git

### Windows
Download and install from https://git-scm.com/download/win

During installation:
- Choose "Git from the command line and also from 3rd-party software"
- Choose "Use Visual Studio Code as Git's default editor" if VS Code is already installed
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

You need Python 3.11 or 3.12. Do NOT use 3.13 yet — PySide6 compatibility is still catching up.

### Windows
Download Python 3.12 from https://www.python.org/downloads/

During installation:
- **Check "Add Python to PATH"** — critical, do not skip this
- Choose "Customize installation"
- Ensure pip is checked
- Install for all users if you are the only user on the machine

Verify in PowerShell:
```powershell
python --version
pip --version
```

### macOS
The system Python should not be used for development. Install via Homebrew:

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

## Step 3 — Install VS Code

Download from https://code.visualstudio.com/ on both machines.

**Extensions to install on both machines:**

Open VS Code, go to Extensions (`Ctrl+Shift+X` / `Cmd+Shift+X`) and install:

| Extension | Purpose |
|---|---|
| Python (Microsoft) | Core Python support, IntelliSense |
| Pylance | Fast type checking and autocomplete |
| Ruff | Fast Python linter and formatter |
| GitLens | Enhanced Git integration |
| SQLite Viewer | Preview SQLite database files directly in VS Code |
| Todo Tree | Track TODO comments in code |

---

## Step 4 — Create the GitHub Repository

Go to https://github.com and create a new repository:
- Name: `dendrite-helms`
- Visibility: **Private** — this is proprietary work
- Initialize with a README: Yes
- Add .gitignore: Python
- License: None (private project)

---

## Step 5 — Set Up the Project on Your First Machine

Choose whichever machine you are on right now. We will replicate to the second machine in Step 7.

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

With the virtual environment active on both platforms:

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

This records the exact versions of everything installed. The other machine will use this file to install identical versions.

### Create the .gitignore

The Python .gitignore from GitHub already covers most things, but add these lines to it:

```
# Virtual environment — never committed, recreated per machine
venv/

# SQLite database files — project files, not source code
*.db
*.sqlite
*.dhelms

# Python cache
__pycache__/
*.pyc
*.pyo

# VS Code workspace settings (optional — remove if you want to share settings)
.vscode/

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

Run it:

**Windows:**
```powershell
python app/main.py
```

**macOS:**
```bash
python3.12 app/main.py
```

A window should appear with the title **"Dendrite HELMS — Harness, Electrical Logic Manager and Simulations"**. This confirms PySide6 is installed and working correctly on that machine.

### Commit and push everything

```bash
git add .
git commit -m "Phase 1 — initial project structure and environment setup"
git push origin main
```

---

## Step 6 — Configure VS Code for the Project

Open the project folder in VS Code:
```bash
code .
```

Select the Python interpreter — press `Ctrl+Shift+P` / `Cmd+Shift+P`, type "Python: Select Interpreter", and choose the one inside your `venv` folder:
- macOS: `./venv/bin/python`
- Windows: `.\venv\Scripts\python.exe`

Create a VS Code launch configuration for easy debugging. Create `.vscode/launch.json`:

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Run Dendrite HELMS",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/app/main.py",
            "console": "integratedTerminal",
            "justMyCode": true
        }
    ]
}
```

Now you can run and debug with **F5** from anywhere in the project.

---

## Step 7 — Set Up the Second Machine

On the second machine, after installing Git, Python, and VS Code following Steps 1–3:

### Clone the repository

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

### Install dependencies from requirements.txt

```bash
pip install -r requirements.txt
```

This installs the exact same versions as the first machine.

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

## Step 8 — Daily Workflow Between Machines

This is the routine you follow every time you switch locations:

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

That is it. All code changes sync instantly. The virtual environment and installed packages do not sync — they live only on each machine — but since they are created from `requirements.txt` they are always identical.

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

---

## Step 9 — Branching Strategy

For this project a simple two-branch strategy is all you need:

- `main` — always working, always runnable. Only commit things that work.
- `dev` — active development. Work here, merge to main when a phase milestone is reached and tested.

Create the dev branch:
```bash
git checkout -b dev
git push origin dev
```

Work on `dev`. When a phase milestone is complete and tested, merge to `main`:
```bash
git checkout main
git merge dev
git push origin main
git checkout dev
```

---

## Setup Checklist

### Both Machines
- [ ] Git installed and configured with name and email
- [ ] Python 3.12 installed
- [ ] VS Code installed with Python, Pylance, Ruff, GitLens, SQLite Viewer, Todo Tree extensions
- [ ] Repository `dendrite-helms` cloned from GitHub
- [ ] Virtual environment created inside project folder (`venv/`)
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Python interpreter set in VS Code to venv
- [ ] Launch configuration created (F5 runs the app)
- [ ] `python app/main.py` runs and shows Dendrite HELMS window

---

## Quick Reference Card

| Task | Windows | macOS |
|---|---|---|
| Activate venv | `venv\Scripts\activate` | `source venv/bin/activate` |
| Run app | `python app/main.py` | `python3.12 app/main.py` |
| Pull latest | `git pull origin main` | `git pull origin main` |
| Push work | `git add . && git commit -m "..." && git push` | Same |
| Install new package | `pip install X && pip freeze > requirements.txt` | Same |
| Switch to dev | `git checkout dev` | Same |
| Merge to main | `git checkout main && git merge dev && git push` | Same |

---

*Dendrite HELMS — Harness, Electrical Logic Manager and Simulations*
*Development Environment Setup Guide — March 2026*
