# NBU Report Params Auto-Parser

A Python tool that automatically scrapes the National Bank of Ukraine (NBU) taxonomy page for non-banking financial institutions (Rules № 123) and downloads all associated parameter files, dictionaries, and documentation into organized, date-stamped folders.

## Features
- **Comprehensive:** Downloads all `.xlsx`, `.docx`, `.pdf` and other document files linked in the NBU taxonomy table.
- **Smart Filtering:** Automatically excludes XML Schema Definition (`.xsd`) files as requested.
- **Structured Output:** Automatically creates a date-stamped root directory (e.g. `NBU_Params (14.07.2026)`) containing a dedicated subfolder for each report code (e.g. `IR6`, `FR0`, `IRPL`, etc.).
- **Deduplication & Conflict Resolution:** Prevents duplicate downloads for the exact same file in the same cell, but correctly clones shared parameter dictionaries across different report folders. Safely renames duplicate filenames.
- **Graphical Interface (GUI):** Easy-to-use application window built with `tkinter` for selecting the output directory and viewing logs in real-time.
- **CLI Mode:** Full terminal support for automated scripts or server environments.
- **CI/CD Built-in:** Includes a GitHub Actions pipeline that automatically builds a standalone Windows executable (`.exe`) on every push to the main branch.

## Installation

### Option 1: Using the Standalone Windows Executable (.exe)
1. Navigate to the **Actions** tab in this GitHub repository.
2. Select the latest successful **Build Windows EXE** workflow run.
3. Scroll down to the **Artifacts** section and download the `NBU_Parser_Windows.zip` file.
4. Extract the `.zip` file and double-click `NBU_Parser.exe` to launch the GUI. No Python installation required!

### Option 2: Running from Source (Python)
Ensure you have Python 3.8+ installed on your system.

```bash
# Clone the repository
git clone https://github.com/tmaksymovych/NBU-report-params-parser.git
cd NBU-report-params-parser

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows use: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Graphical Interface (GUI)
To run the interactive window:
```bash
python nbu_gui.py
```
- Click **Browse...** to select where you want the downloaded files saved.
- Click **Start Download** to begin the process. The console log area will display the real-time progress.

### Command Line Interface (CLI)
You can run the core parser directly from the terminal.

```bash
# Basic run (saves to current directory)
python nbu_parser.py

# Specify an output directory
python nbu_parser.py --output-dir /path/to/my/folder

# Preview what would be downloaded without actually downloading files
python nbu_parser.py --dry-run
```

## Project Structure
- `nbu_parser.py`: Core logic for scraping the webpage and downloading files.
- `nbu_gui.py`: The `tkinter`-based graphical interface.
- `requirements.txt`: Python package dependencies.
- `.github/workflows/build_exe.yml`: CI/CD pipeline configuring PyInstaller to create the Windows `.exe`.
