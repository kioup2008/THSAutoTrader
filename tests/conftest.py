"""Shared pytest fixtures and test setup.

This project targets Windows and imports several Windows-only libraries
(pywin32, pywinauto) as well as GUI/automation libraries (pyautogui,
keyboard, pytesseract) at module import time. The test suite runs on any
platform, so we register lightweight stand-ins for those modules in
``sys.modules`` before the source packages are imported. This lets us unit
test the platform-independent logic without a real Windows environment.
"""

import sys
import types
from unittest.mock import MagicMock

import pytest


def _install_stub(name):
    """Register a MagicMock backed module in ``sys.modules`` if absent."""
    if name in sys.modules:
        return sys.modules[name]
    module = MagicMock(name=name)
    module.__name__ = name
    sys.modules[name] = module
    return module


# Windows-only / GUI automation dependencies that are not installable or
# usable in the CI/test environment. Registering stubs keeps import side
# effects harmless during collection.
for _mod in [
    "win32gui",
    "win32con",
    "win32api",
    "win32process",
    "psutil",
    "pywinauto",
    "pywinauto.clipboard",
    "pyautogui",
    "keyboard",
    "pytesseract",
    "tkinter",
    "tkinter.ttk",
]:
    _install_stub(_mod)

sys.modules["tkinter"].ttk = sys.modules["tkinter.ttk"]

# ``from pywinauto import Desktop`` and ``from pywinauto.clipboard import GetData``
# need concrete attributes on the stubbed package.
sys.modules["pywinauto"].Desktop = MagicMock(name="Desktop")
sys.modules["pywinauto.clipboard"].GetData = MagicMock(name="GetData")

# ``pytesseract.pytesseract.tesseract_cmd = ...`` must be assignable.
sys.modules["pytesseract"].pytesseract = types.SimpleNamespace(tesseract_cmd="")


@pytest.fixture(autouse=True)
def _reset_logger_singleton():
    """Ensure the ``Logger`` singleton does not leak state between tests."""
    try:
        from src.util.logger import Logger
    except Exception:
        yield
        return
    Logger._instance = None
    yield
    Logger._instance = None
