"""
J.A.R.V.I.S. — System Tray  v1.0

Runs JARVIS as a Windows system tray icon (near the clock).
• Left-click  → toggle HUD visibility
• Right-click → context menu: Show HUD / Terminal Mode / Mute / Status / Exit

Requires: pystray + Pillow (PIL)

How to use:
  python main_tray.py          ← starts JARVIS minimised to tray
  (HUD is hidden by default, click tray icon to show)

The tray runs alongside main_gui.py. This module is imported by main_tray.py.
"""

import os
import sys
import threading
from pathlib import Path
from typing import Callable, Optional

try:
    import pystray                               # type: ignore
    from pystray import MenuItem as item, Menu   # type: ignore
    _PYSTRAY_OK = True
except ImportError:
    _PYSTRAY_OK = False

try:
    from PIL import Image, ImageDraw             # type: ignore
    _PIL_OK = True
except ImportError:
    _PIL_OK = False


# ── Tray Icon Image ───────────────────────────────────────────────────────────

def _make_tray_icon(size: int = 64, active: bool = True) -> "Image.Image":
    """
    Generate a simple 'J' arc icon in Iron Man blue/gold.
    Active = bright cyan arc. Inactive = dim grey.
    Falls back to a solid blue square if PIL not available.
    """
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    bg_colour   = (0, 10, 20, 220)          # near-black background
    ring_colour = (0, 200, 255, 255) if active else (80, 100, 120, 200)   # cyan / dim
    text_colour = (255, 200, 0, 255) if active else (120, 120, 120, 200)  # gold / dim

    # Background circle
    draw.ellipse([2, 2, size - 2, size - 2], fill=bg_colour, outline=ring_colour, width=3)

    # Draw 'J' in the centre
    font_size = size // 2
    x = size // 2 - font_size // 4
    y = size // 2 - font_size // 2
    draw.text((x, y), "J", fill=text_colour)

    return img


def _load_icon_image(active: bool = True) -> "Image.Image":
    """Try to load a custom icon file, fall back to generated icon."""
    icon_path = Path("assets") / "tray_icon.png"
    if icon_path.exists() and _PIL_OK:
        try:
            img = Image.open(icon_path).convert("RGBA")
            if not active:
                # Desaturate for inactive state
                r, g, b, a = img.split()
                grey = Image.merge("L", [r]).point(lambda x: x // 3)
                img = Image.merge("RGBA", [grey, grey, grey, a])
            return img
        except Exception:
            pass
    if _PIL_OK:
        return _make_tray_icon(active=active)
    # Minimal fallback — 16x16 solid blue
    img = Image.new("RGB", (16, 16), (0, 120, 200))
    return img


# ── Tray Controller ───────────────────────────────────────────────────────────

class JarvisTray:
    """
    System tray controller. Attach to a running JarvisHUD + pipeline.

    Usage:
        tray = JarvisTray(
            on_show_hud=lambda: hud.show(),
            on_hide_hud=lambda: hud.hide(),
            on_mute=lambda: pipeline.tts.toggle_mute(),
            on_exit=lambda: os._exit(0),
            get_status=lambda: "Online",
        )
        tray.start()
    """

    def __init__(
        self,
        on_show_hud:  Callable,
        on_hide_hud:  Callable,
        on_mute:      Callable,
        on_exit:      Callable,
        get_status:   Optional[Callable] = None,
        on_terminal:  Optional[Callable] = None,
    ):
        self._on_show_hud  = on_show_hud
        self._on_hide_hud  = on_hide_hud
        self._on_mute      = on_mute
        self._on_exit      = on_exit
        self._get_status   = get_status or (lambda: "J.A.R.V.I.S. Online")
        self._on_terminal  = on_terminal
        self._hud_visible  = False
        self._muted        = False
        self._icon: Optional[pystray.Icon] = None

    # ── Menu Actions ──────────────────────────────────────────────────────────

    def _action_toggle_hud(self, icon=None, item=None):
        if self._hud_visible:
            self._on_hide_hud()
            self._hud_visible = False
        else:
            self._on_show_hud()
            self._hud_visible = True
        self._update_menu()

    def _action_show_hud(self, icon=None, item=None):
        self._on_show_hud()
        self._hud_visible = True
        self._update_menu()

    def _action_mute(self, icon=None, item=None):
        self._on_mute()
        self._muted = not self._muted
        # Update icon to dimmed when muted
        if self._icon:
            self._icon.icon = _load_icon_image(active=not self._muted)
        self._update_menu()

    def _action_status(self, icon=None, item=None):
        status = self._get_status()
        if self._icon:
            self._icon.notify(status, "J.A.R.V.I.S. Status")

    def _action_terminal(self, icon=None, item=None):
        if self._on_terminal:
            self._on_terminal()

    def _action_exit(self, icon=None, item=None):
        if self._icon:
            self._icon.stop()
        self._on_exit()

    # ── Menu Builder ──────────────────────────────────────────────────────────

    def _build_menu(self):
        if not _PYSTRAY_OK:
            return None

        hud_label = "Hide HUD" if self._hud_visible else "Show HUD"
        mute_label = "Unmute JARVIS" if self._muted else "Mute JARVIS"

        items = [
            item(hud_label,     self._action_toggle_hud, default=True),
            item(mute_label,    self._action_mute),
            item("Status",      self._action_status),
            pystray.Menu.SEPARATOR,
            item("Exit JARVIS", self._action_exit),
        ]

        if self._on_terminal:
            items.insert(2, item("Open Terminal", self._action_terminal))

        return pystray.Menu(*items)

    def _update_menu(self):
        if self._icon:
            self._icon.menu = self._build_menu()

    # ── Start ─────────────────────────────────────────────────────────────────

    def start(self, show_hud_on_start: bool = True):
        """Start the tray icon in a daemon thread."""
        if not _PYSTRAY_OK or not _PIL_OK:
            print(
                "  [Tray] pystray or Pillow not installed — tray icon unavailable.\n"
                "         Run:  pip install pystray Pillow"
            )
            return

        if show_hud_on_start:
            self._hud_visible = True

        icon_img = _load_icon_image(active=True)
        self._icon = pystray.Icon(
            name="JARVIS",
            icon=icon_img,
            title="J.A.R.V.I.S. — Online",
            menu=self._build_menu(),
        )

        t = threading.Thread(
            target=self._icon.run,
            daemon=True,
            name="SystemTray",
        )
        t.start()
        print("  [Tray] System tray icon active.")

    def set_status(self, status: str):
        """Update the tooltip shown on hover."""
        if self._icon:
            self._icon.title = f"J.A.R.V.I.S. — {status}"

    def notify(self, message: str, title: str = "J.A.R.V.I.S."):
        """Show a Windows tray notification bubble."""
        if self._icon:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def stop(self):
        if self._icon:
            self._icon.stop()
