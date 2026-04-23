import importlib
from typing import Dict, List

from scripts.common import command_exists


PYTHON_DEPENDENCIES = [
    ("docx", "python-docx"),
    ("fitz", "PyMuPDF"),
    ("pypdf", "pypdf"),
    ("gtts", "gTTS"),
    ("mutagen", "mutagen"),
    ("rich", "rich"),
]


def run_health_checks() -> Dict[str, List[str]]:
    missing_python: List[str] = []
    for module_name, package_name in PYTHON_DEPENDENCIES:
        try:
            importlib.import_module(module_name)
        except Exception:
            missing_python.append(package_name)

    missing_system: List[str] = []
    for command in ["node", "ffmpeg"]:
        if not command_exists(command):
            missing_system.append(command)

    warnings: List[str] = []
    if "ffmpeg" in missing_system:
        warnings.append("FFmpeg is missing; video export and some audio conversions will be skipped.")
    if "node" in missing_system:
        warnings.append("Node.js is missing; Puppeteer-based video capture will be skipped.")

    return {
        "missing_python": missing_python,
        "missing_system": missing_system,
        "warnings": warnings,
    }
