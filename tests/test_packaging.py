import configparser
import tomllib
from pathlib import Path
from struct import unpack

from devmask import __version__


ROOT = Path(__file__).resolve().parents[1]


def test_gui_desktop_entry_has_complete_snap_launcher_metadata() -> None:
    desktop = configparser.ConfigParser(interpolation=None)
    assert desktop.read(ROOT / "snap/gui/devmask-gui.desktop")
    assert dict(desktop["Desktop Entry"]) == {
        "version": "1.0",
        "type": "Application",
        "name": "DevMask",
        "comment": "Disposable email inbox and synthetic QA identity generator",
        "exec": "devmask.devmask-gui",
        "icon": "${SNAP}/meta/gui/icon.png",
        "terminal": "false",
        "categories": "Development;Utility;",
    }


def test_package_and_snap_versions_match_official_icon_dimensions() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    snapcraft = (ROOT / "snap/snapcraft.yaml").read_text()
    assert __version__ == project["project"]["version"] == "1.0.2"
    assert "version: '1.0.2'" in snapcraft
    assert "icon: snap/gui/icon.png" in snapcraft

    image = (ROOT / "snap/gui/icon.png").read_bytes()
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    assert unpack(">II", image[16:24]) == (512, 512)
    assert image[25] == 6
