"""
J.A.R.V.I.S. — Iron Man HUD  |  Black + Cyan Edition  |  v2.0

Layout:
  ┌─────────────────────────────────────────────────────────────────┐
  │  J . A . R . V . I . S .             ● STATUS    HH:MM  —  ✕  │
  ├──────────────┬──────────────────────────┬───────────────────────┤
  │  SYSTEM      │                          │  CONVERSATION         │
  │  METRICS     │     [ ARC REACTOR ]      │  ─────────────────    │
  │              │      ─ animated ─        │  You: ...             │
  │  CPU   ░░█   │                          │  JARVIS: ...          │
  │  RAM   ░░█   │       ● STANDBY          │  You: ...             │
  │  DISK  ░░█   │                          │  JARVIS: ...          │
  │  BATT  ░░█   │                          │                       │
  │              │                          │                       │
  │  HH:MM:SS    │                          │                       │
  ├──────────────┴──────────────────────────┴───────────────────────┤
  │  [ Type a command or say 'jarvis'...                 ]  SEND   │
  └─────────────────────────────────────────────────────────────────┘
"""

import math
import sys
from datetime import datetime
from typing import Callable, Optional

import psutil
from PyQt6.QtCore import Qt, QTimer, QObject, QRectF, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush, QRadialGradient,
    QFont, QKeyEvent, QMouseEvent,
)
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QFrame,
)


# ══════════════════════════════════════════════════════════════════════════════
# PALETTE  —  Cinematic Iron Man Edition  (dim + arc-reactor + gold accent)
# ══════════════════════════════════════════════════════════════════════════════

BG        = "#020408"      # near-black deep-space
PANEL_BG  = "#040810"      # very dark panels
BORDER    = "#0d2030"      # dim border line
CYAN      = "#00c8e0"      # arc-reactor cyan (slightly desaturated)
CYAN_G    = "#00e090"      # listening green
GOLD      = "#c89010"      # Iron Man gold accent
AMBER     = "#e0a010"      # warm amber highlight
TEXT      = "#6ab8ce"      # dim body text
TEXT_DIM  = "#182838"      # very dim secondary
USER_BG   = "#060e18"      # user bubble background
JAR_BG    = "#030a10"      # jarvis bubble background
DANGER    = "#e03030"      # alert red
WARN      = "#d09010"      # warning amber


def qc(hex_col: str, alpha: int = 255) -> QColor:
    c = QColor(hex_col)
    c.setAlpha(alpha)
    return c


# ══════════════════════════════════════════════════════════════════════════════
# STATE
# ══════════════════════════════════════════════════════════════════════════════

class State:
    SLEEP  = "STANDBY"
    LISTEN = "LISTENING"
    THINK  = "PROCESSING"
    SPEAK  = "SPEAKING"


# ══════════════════════════════════════════════════════════════════════════════
# THREAD-SAFE SIGNAL BUS
# ══════════════════════════════════════════════════════════════════════════════

class HUDSignals(QObject):
    state_changed = pyqtSignal(str)
    user_spoke    = pyqtSignal(str)
    jarvis_token  = pyqtSignal(str)
    jarvis_done   = pyqtSignal()


# ══════════════════════════════════════════════════════════════════════════════
# SCAN OVERLAY  —  transparent full-window cinematic effects
# ══════════════════════════════════════════════════════════════════════════════

class ScanOverlay(QWidget):
    """
    Transparent child widget that draws:
      • Corner bracket decorations (Iron Man HUD corners)
      • Slow horizontal sweep scan line with soft glow halo
    Mouse events pass through (WA_TransparentForMouseEvents).
    """

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._scan_y  = 0.0
        self._phase   = 0.0

        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(33)  # ~30 fps

    def _tick(self):
        H = max(self.height(), 1)
        self._scan_y = (self._scan_y + 0.55) % H
        self._phase  += 0.018
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = float(self.width()), float(self.height())

        # ── Corner brackets ───────────────────────────────────────────────────
        L  = 32        # arm length
        LW = 1.6       # line width
        pen_c = QPen(qc(CYAN, 80))
        pen_c.setWidthF(LW)
        p.setPen(pen_c)
        for cx, cy, dx, dy in [
            (4, 4,         1,  1),
            (W - 4, 4,    -1,  1),
            (4, H - 4,     1, -1),
            (W - 4, H - 4,-1, -1),
        ]:
            p.drawLine(QPointF(cx, cy), QPointF(cx + dx * L, cy))
            p.drawLine(QPointF(cx, cy), QPointF(cx, cy + dy * L))

        # ── Sweep scan line with soft glow ────────────────────────────────────
        sy = self._scan_y
        for offset, alpha in [(-4, 3), (-3, 7), (-2, 14), (-1, 24),
                               (0, 38), (1, 24), (2, 14), (3, 7), (4, 3)]:
            y = sy + offset
            if 0.0 <= y <= H:
                sp = QPen(qc(CYAN, alpha))
                sp.setWidthF(1.0)
                p.setPen(sp)
                p.drawLine(QPointF(0.0, y), QPointF(W, y))

        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# ARC REACTOR WIDGET
# ══════════════════════════════════════════════════════════════════════════════

class ArcReactor(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(260, 260)

        self.state  = State.SLEEP
        self._a1    = 0.0
        self._a2    = 180.0
        self._a3    = 0.0
        self._pulse = 0.0
        self._bars  = [0.02] * 24
        self._btgt  = [0.02] * 24

        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(33)   # ~30 fps

    def set_state(self, s: str):
        self.state = s

    def _tick(self):
        import random
        spd = 1.8 if self.state == State.THINK else 0.7
        self._a1    = (self._a1 + 1.0 * spd) % 360
        self._a2    = (self._a2 - 1.7 * spd) % 360
        self._a3    = (self._a3 + 0.28)       % 360
        self._pulse += 0.07

        active = self.state in (State.LISTEN, State.SPEAK)
        for i in range(24):
            self._btgt[i] = random.uniform(0.15, 0.95) if active else 0.03
            self._bars[i] += (self._btgt[i] - self._bars[i]) * 0.25

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h   = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        R = min(w, h) / 2.0 - 12

        # ── Background glow ───────────────────────────────────────────────────
        p.setPen(Qt.PenStyle.NoPen)
        bg_g = QRadialGradient(cx, cy, R)
        bg_g.setColorAt(0,   qc("#001a22", 60))
        bg_g.setColorAt(1.0, qc("#000000", 0))
        p.setBrush(QBrush(bg_g))
        p.drawEllipse(QRectF(cx - R, cy - R, R * 2, R * 2))

        # ── Outer ring ────────────────────────────────────────────────────────
        p.setBrush(Qt.BrushStyle.NoBrush)
        pen = QPen(qc(CYAN, 35))
        pen.setWidthF(0.8)
        p.setPen(pen)
        p.drawEllipse(QRectF(cx - R, cy - R, R * 2, R * 2))

        # ── Tick marks (24 positions) ─────────────────────────────────────────
        tk = QPen(qc(CYAN, 70))
        tk.setWidthF(1.2)
        p.setPen(tk)
        for i in range(24):
            ang = math.radians(i * 15)
            ln  = 8 if i % 6 == 0 else (5 if i % 3 == 0 else 3)
            x1  = cx + (R - ln) * math.cos(ang)
            y1  = cy + (R - ln) * math.sin(ang)
            x2  = cx + R * math.cos(ang)
            y2  = cy + R * math.sin(ang)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # ── Waveform bars (radial) ─────────────────────────────────────────────
        ri = R * 0.50
        ro = R * 0.70
        for i in range(24):
            ang     = math.radians(i * 15 - 90)
            val     = self._bars[i]
            r_outer = ri + (ro - ri) * val
            alpha   = int(50 + val * 200)
            col     = qc(CYAN_G if self.state == State.LISTEN else CYAN, alpha)
            wp      = QPen(col)
            wp.setWidthF(3.0)
            wp.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(wp)
            x1 = cx + ri * math.cos(ang)
            y1 = cy + ri * math.sin(ang)
            x2 = cx + r_outer * math.cos(ang)
            y2 = cy + r_outer * math.sin(ang)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # ── Rotating arc 1 — bright, CW ───────────────────────────────────────
        ar = R * 0.45
        p.setBrush(Qt.BrushStyle.NoBrush)

        pen1 = QPen(qc(CYAN, 220))
        pen1.setWidthF(2.5)
        pen1.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen1)
        p.drawArc(QRectF(cx - ar, cy - ar, ar * 2, ar * 2),
                  int(self._a1 * 16), int(90 * 16))

        # ── Arc 2 — medium, CCW ───────────────────────────────────────────────
        ar2  = ar - 7
        pen2 = QPen(qc(CYAN, 110))
        pen2.setWidthF(1.5)
        pen2.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen2)
        p.drawArc(QRectF(cx - ar2, cy - ar2, ar2 * 2, ar2 * 2),
                  int(self._a2 * 16), int(55 * 16))

        # ── Arc 3 — slow sweep ────────────────────────────────────────────────
        ar3  = ar - 2
        pen3 = QPen(qc(CYAN, 35))
        pen3.setWidthF(1.0)
        p.setPen(pen3)
        p.drawArc(QRectF(cx - ar3, cy - ar3, ar3 * 2, ar3 * 2),
                  int(self._a3 * 16), int(210 * 16))

        # ── Inner ring ────────────────────────────────────────────────────────
        ir  = R * 0.22
        pi_ = QPen(qc(CYAN, 55))
        pi_.setWidthF(0.8)
        p.setPen(pi_)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(cx - ir, cy - ir, ir * 2, ir * 2))

        # ── Core glow ─────────────────────────────────────────────────────────
        ps = 0.80 + 0.20 * math.sin(self._pulse)
        cr = ir * 0.62 * ps

        core_colors = {
            State.SLEEP:  qc(CYAN,      90),
            State.LISTEN: qc(CYAN_G,   170),
            State.THINK:  qc("#00aaff", 180),
            State.SPEAK:  qc(CYAN,     230),
        }
        sc  = core_colors.get(self.state, qc(CYAN, 90))
        sc0 = QColor(sc.red(), sc.green(), sc.blue(), 0)

        cg = QRadialGradient(cx, cy, cr * 2.8)
        cg.setColorAt(0,   sc)
        cg.setColorAt(0.4, QColor(sc.red(), sc.green(), sc.blue(), sc.alpha() // 3))
        cg.setColorAt(1,   sc0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(cg))
        p.drawEllipse(QRectF(cx - cr * 2.8, cy - cr * 2.8, cr * 5.6, cr * 5.6))

        # Core solid sphere
        cf = QRadialGradient(cx - cr * 0.15, cy - cr * 0.15, cr)
        cf.setColorAt(0,   qc("#d0f5ff", 255))
        cf.setColorAt(0.5, qc(CYAN,      200))
        cf.setColorAt(1,   qc("#003344", 200))
        p.setBrush(QBrush(cf))
        p.drawEllipse(QRectF(cx - cr, cy - cr, cr * 2, cr * 2))

        # ── State label ───────────────────────────────────────────────────────
        font = QFont("Courier New", 8)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 4)
        p.setFont(font)

        lbl_cols = {
            State.SLEEP:  qc(CYAN,       70),
            State.LISTEN: qc(CYAN_G,    210),
            State.THINK:  qc("#00aaff", 200),
            State.SPEAK:  qc(CYAN,      220),
        }
        p.setPen(QPen(lbl_cols.get(self.state, qc(CYAN, 100))))
        lbl_y = cy + R * 0.84
        p.drawText(QRectF(0, lbl_y - 10, w, 20),
                   Qt.AlignmentFlag.AlignHCenter, f"● {self.state}")

        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# TYPING INDICATOR
# ══════════════════════════════════════════════════════════════════════════════

class TypingDots(QWidget):
    """Three pulsing dots — shown in conversation while Jarvis is thinking."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedHeight(30)
        self._phase = 0
        self._t = QTimer(self)
        self._t.timeout.connect(self._tick)

    def showEvent(self, e):
        self._t.start(340)
        super().showEvent(e)

    def hideEvent(self, e):
        self._t.stop()
        super().hideEvent(e)

    def _tick(self):
        self._phase = (self._phase + 1) % 9
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        for i in range(3):
            t     = (self._phase + i * 3) % 9
            scale = 1.0 if t < 3 else (0.62 if t < 6 else 0.32)
            r     = 4.5 * scale
            alpha = int(235 * scale)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(qc(CYAN, alpha)))
            x = cx - 16 + i * 16
            p.drawEllipse(QRectF(x - r, cy - r, r * 2, r * 2))
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# VOICE WAVEFORM
# ══════════════════════════════════════════════════════════════════════════════

class VoiceWave(QWidget):
    """Animated frequency bars — shown at bottom of HUD while Jarvis is listening."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedHeight(38)
        self._bars    = [0.08] * 40
        self._targets = [0.08] * 40
        self._t = QTimer(self)
        self._t.timeout.connect(self._tick)

    def showEvent(self, e):
        self._t.start(35)
        super().showEvent(e)

    def hideEvent(self, e):
        self._t.stop()
        self._bars    = [0.08] * 40
        self._targets = [0.08] * 40
        super().hideEvent(e)

    def _tick(self):
        import random
        for i in range(40):
            self._targets[i] = random.uniform(0.04, 0.96)
            self._bars[i]   += (self._targets[i] - self._bars[i]) * 0.28
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = float(self.width()), float(self.height())
        bw   = W / 40.0
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(40):
            h     = max(2.0, self._bars[i] * (H - 6))
            alpha = int(70 + self._bars[i] * 185)
            p.setBrush(QBrush(qc(CYAN_G, alpha)))
            p.drawRoundedRect(
                QRectF(i * bw + bw * 0.12, (H - h) / 2.0, bw * 0.76, h),
                1.5, 1.5,
            )
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# METRICS WIDGET
# ══════════════════════════════════════════════════════════════════════════════

class MetricsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(210)

        self._cpu      = 0.0
        self._ram      = 0.0
        self._disk     = 0.0
        self._bat      = 100.0
        self._plugged  = True
        self._time     = ""
        self._date     = ""

        # GPU (pynvml) — graceful fallback if not available
        self._gpu_load:  float = 0.0
        self._gpu_vram:  float = 0.0
        self._gpu_temp:  float = 0.0
        self._gpu_ok:    bool  = False
        self._nvml_tried: bool = False
        self._nvml_handle      = None

        t = QTimer(self)
        t.timeout.connect(self._poll)
        t.start(2000)
        self._poll()

    def _poll(self):
        self._cpu  = psutil.cpu_percent(interval=None)
        vm         = psutil.virtual_memory()
        self._ram  = vm.percent
        dk         = psutil.disk_usage("C:\\")
        self._disk = dk.percent
        bat        = psutil.sensors_battery()
        if bat:
            self._bat     = bat.percent
            self._plugged = bat.power_plugged
        self._time = datetime.now().strftime("%H:%M:%S")
        self._date = datetime.now().strftime("%a  %d %b %Y")

        # GPU metrics via pynvml (NVIDIA)
        if not self._nvml_tried:
            self._nvml_tried = True
            try:
                import pynvml
                pynvml.nvmlInit()
                self._nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                self._gpu_ok = True
            except Exception:
                self._nvml_handle = None
        if self._gpu_ok and self._nvml_handle is not None:
            try:
                import pynvml
                util = pynvml.nvmlDeviceGetUtilizationRates(self._nvml_handle)
                mem  = pynvml.nvmlDeviceGetMemoryInfo(self._nvml_handle)
                self._gpu_load = float(util.gpu)
                self._gpu_vram = 100.0 * mem.used / mem.total
                self._gpu_temp = float(pynvml.nvmlDeviceGetTemperature(
                    self._nvml_handle, pynvml.NVML_TEMPERATURE_GPU
                ))
            except Exception:
                pass

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W = self.width()

        # Section header
        f_hdr = QFont("Courier New", 8)
        f_hdr.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3)
        f_hdr.setBold(True)
        p.setFont(f_hdr)
        p.setPen(QPen(qc(GOLD, 180)))
        p.drawText(QRectF(0, 12, W, 16), Qt.AlignmentFlag.AlignLeft, "SYSTEM METRICS")

        sep = QPen(qc(BORDER, 140))
        sep.setWidthF(0.5)
        p.setPen(sep)
        p.drawLine(QPointF(0, 32), QPointF(W, 32))

        metrics = [
            ("CPU",  self._cpu,  False),
            ("RAM",  self._ram,  False),
            ("DISK", self._disk, False),
            ("BATT", self._bat,  True),
        ]
        if self._gpu_ok:
            metrics.append(("GPU",  self._gpu_load, False))
            metrics.append(("VRAM", self._gpu_vram, False))

        y = 46
        f_lbl = QFont("Courier New", 8)
        f_val = QFont("Courier New", 7)

        for label, val, is_batt in metrics:
            ratio = val / 100.0

            p.setFont(f_lbl)
            p.setPen(QPen(qc(CYAN, 130)))
            p.drawText(QRectF(0, y - 1, W * 0.55, 14), Qt.AlignmentFlag.AlignLeft, label)

            suffix = " ⚡" if (is_batt and self._plugged) else "%"
            p.setFont(f_val)
            p.setPen(QPen(qc(CYAN, 80)))
            p.drawText(QRectF(0, y - 1, W - 2, 14), Qt.AlignmentFlag.AlignRight,
                       f"{val:.0f}{suffix}")
            y += 15

            # Track
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(qc(BORDER, 100)))
            p.drawRoundedRect(QRectF(0, y, W - 4, 3), 1.5, 1.5)

            # Fill — danger/warn/normal colouring
            fc = qc(DANGER if ratio > 0.88 else (WARN if ratio > 0.72 else CYAN), 200)
            p.setBrush(QBrush(fc))
            fw = max(3.0, (W - 4) * ratio)
            p.drawRoundedRect(QRectF(0, y, fw, 3), 1.5, 1.5)
            y += 24

        # GPU temperature
        if self._gpu_ok:
            p.setPen(sep)
            p.drawLine(QPointF(0, y), QPointF(W, y))
            y += 12
            p.setFont(f_val)
            temp_col = DANGER if self._gpu_temp > 85 else (WARN if self._gpu_temp > 75 else CYAN)
            p.setPen(QPen(qc(temp_col, 160)))
            p.drawText(QRectF(0, y, W, 14), Qt.AlignmentFlag.AlignLeft,
                       f"GPU TEMP  {self._gpu_temp:.0f}°C")
            y += 22

        # Clock
        y += 4
        p.setPen(sep)
        p.drawLine(QPointF(0, y), QPointF(W, y))
        y += 16

        f_clk = QFont("Courier New", 15)
        f_clk.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
        p.setFont(f_clk)
        p.setPen(QPen(qc(CYAN, 200)))
        p.drawText(QRectF(0, y, W, 28), Qt.AlignmentFlag.AlignLeft, self._time)
        y += 32

        f_dt = QFont("Courier New", 8)
        p.setFont(f_dt)
        p.setPen(QPen(qc(GOLD, 100)))
        p.drawText(QRectF(0, y, W, 16), Qt.AlignmentFlag.AlignLeft, self._date)

        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# CONVERSATION FEED
# ══════════════════════════════════════════════════════════════════════════════

class MsgBubble(QFrame):
    """Single chat message bubble."""

    def __init__(self, role: str, text: str = ""):
        super().__init__()
        is_jarvis = role.upper() == "JARVIS"
        bg        = JAR_BG if is_jarvis else USER_BG
        border    = CYAN   if is_jarvis else CYAN_G
        side      = "left" if is_jarvis else "right"

        self.setObjectName("bubble")
        self.setStyleSheet(f"""
            QFrame#bubble {{
                background: {bg};
                border-{side}: 2px solid {border};
                border-radius: 2px;
                margin: 2px 6px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(3)

        # Header row: role label + timestamp
        hdr = QWidget()
        hdr.setStyleSheet("background: transparent;")
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(0, 0, 0, 0)
        hdr_lay.setSpacing(0)

        lbl_role = QLabel(role.upper())
        lbl_role.setStyleSheet(f"""
            color: {border};
            font-family: 'Courier New';
            font-size: 7px;
            letter-spacing: 3px;
        """)
        hdr_lay.addWidget(lbl_role)
        hdr_lay.addStretch()

        lbl_time = QLabel(datetime.now().strftime("%H:%M"))
        lbl_time.setStyleSheet(f"""
            color: {TEXT_DIM};
            font-family: 'Courier New';
            font-size: 7px;
            background: transparent;
        """)
        hdr_lay.addWidget(lbl_time)
        lay.addWidget(hdr)

        self._body = QLabel(text)
        self._body.setWordWrap(True)
        self._body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._body.setStyleSheet(f"""
            color: {TEXT};
            font-family: 'Courier New';
            font-size: 10px;
            line-height: 1.6;
            background: transparent;
        """)
        lay.addWidget(self._body)

    def append(self, token: str):
        self._body.setText(self._body.text() + token)


class ConversationFeed(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._live_bubble: Optional[MsgBubble] = None
        self._responding = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header
        hdr = QLabel("CONVERSATION")
        hdr.setFixedHeight(32)
        hdr.setStyleSheet(f"""
            color: {CYAN};
            font-family: 'Courier New';
            font-size: 8px;
            letter-spacing: 3px;
            padding-left: 10px;
            padding-top: 10px;
        """)
        outer.addWidget(hdr)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {BORDER};")
        outer.addWidget(sep)

        # Scroll
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{
                background: #040a0d;
                width: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {BORDER};
                border-radius: 2px;
                min-height: 20px;
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._vlay = QVBoxLayout(self._container)
        self._vlay.setContentsMargins(0, 6, 0, 6)
        self._vlay.setSpacing(4)
        self._vlay.addStretch()

        # Typing dots — always last in layout, hidden by default
        self._dots = TypingDots()
        self._dots.setVisible(False)
        self._vlay.addWidget(self._dots)

        self._scroll.setWidget(self._container)
        outer.addWidget(self._scroll)

    def add_user(self, text: str):
        self._live_bubble  = None
        self._responding   = False
        self._dots.setVisible(False)
        b = MsgBubble("You", text)
        # insert before dots (always the last item)
        self._vlay.insertWidget(self._vlay.count() - 1, b)
        self._scroll_to_bottom()

    def start_jarvis(self):
        self._dots.setVisible(False)
        b = MsgBubble("Jarvis")
        self._vlay.insertWidget(self._vlay.count() - 1, b)
        self._live_bubble = b
        self._responding  = True
        self._scroll_to_bottom()

    def append_token(self, token: str):
        if not self._responding or self._live_bubble is None:
            self.start_jarvis()
        self._live_bubble.append(token)
        self._scroll_to_bottom()

    def finalize(self):
        self._live_bubble = None
        self._responding  = False
        self._dots.setVisible(False)

    def show_thinking(self):
        """Show typing dots while brain is processing (before first token arrives)."""
        self._dots.setVisible(True)
        self._scroll_to_bottom()

    def hide_thinking(self):
        """Hide typing dots."""
        self._dots.setVisible(False)

    def _scroll_to_bottom(self):
        QTimer.singleShot(30, lambda: self._scroll.verticalScrollBar().setValue(
            self._scroll.verticalScrollBar().maximum()
        ))


# ══════════════════════════════════════════════════════════════════════════════
# MAIN HUD WINDOW
# ══════════════════════════════════════════════════════════════════════════════

class JarvisHUD(QMainWindow):
    def __init__(self):
        super().__init__()
        self.signals: HUDSignals                      = HUDSignals()
        self.on_text_submitted: Optional[Callable]    = None
        self._drag_pos                                = None
        self._responding                              = False

        # Frameless + always on top + translucent
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(0.93)       # cinematic semi-transparent overlay
        self.resize(1120, 730)
        self._center()
        self._build_ui()
        self._connect_signals()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet(f"""
            QWidget#root {{
                background: {BG};
                border: 1px solid {BORDER};
                border-radius: 4px;
            }}
        """)
        self.setCentralWidget(root)

        vlay = QVBoxLayout(root)
        vlay.setContentsMargins(0, 0, 0, 0)
        vlay.setSpacing(0)

        vlay.addWidget(self._make_title_bar())
        vlay.addWidget(self._hline())
        main = QWidget()
        main.setStyleSheet("background: transparent;")
        hlay = QHBoxLayout(main)
        hlay.setContentsMargins(0, 0, 0, 0)
        hlay.setSpacing(0)

        # Left — metrics
        left = QWidget()
        left.setStyleSheet(f"background: {PANEL_BG};")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 0, 14, 14)
        self._metrics = MetricsWidget()
        ll.addWidget(self._metrics)
        ll.addStretch()
        hlay.addWidget(left)

        hlay.addWidget(self._vline())

        # Center — reactor
        center = QWidget()
        center.setStyleSheet("background: transparent;")
        cl = QVBoxLayout(center)
        cl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._reactor = ArcReactor()
        cl.addWidget(self._reactor, alignment=Qt.AlignmentFlag.AlignCenter)
        hlay.addWidget(center, stretch=1)

        hlay.addWidget(self._vline())

        # Right — conversation
        self._conv = ConversationFeed()
        self._conv.setFixedWidth(380)
        self._conv.setStyleSheet(f"background: {PANEL_BG};")
        hlay.addWidget(self._conv)

        vlay.addWidget(main, stretch=1)

        # Voice waveform — visible only while listening
        self._voice_wave = VoiceWave()
        self._voice_wave.setVisible(False)
        vlay.addWidget(self._voice_wave)

        vlay.addWidget(self._hline())
        vlay.addWidget(self._make_input_bar())

        # ── Cinematic scan overlay (topmost, transparent) ─────────────────────
        self._scan = ScanOverlay(root)
        self._scan.resize(root.size())
        self._scan.raise_()

    # ── Resize: keep scan overlay covering the entire root widget ─────────────
    def resizeEvent(self, e):
        super().resizeEvent(e)
        root = self.centralWidget()
        if root and hasattr(self, "_scan"):
            self._scan.resize(root.size())
            self._scan.raise_()

    def showEvent(self, e):
        super().showEvent(e)
        root = self.centralWidget()
        if root and hasattr(self, "_scan"):
            self._scan.resize(root.size())
            self._scan.raise_()

    def _make_title_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(46)
        bar.setStyleSheet(f"background: {PANEL_BG};")
        bar.mousePressEvent   = self._bar_press
        bar.mouseMoveEvent    = self._bar_drag
        bar.mouseReleaseEvent = self._bar_release

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 12, 0)

        logo = QLabel("J . A . R . V . I . S .")
        logo.setStyleSheet(f"""
            color: {CYAN};
            font-family: 'Courier New';
            font-size: 13px;
            font-weight: bold;
            letter-spacing: 5px;
        """)
        lay.addWidget(logo)

        mark = QLabel("MARK  L  //  v3.0")
        mark.setStyleSheet(f"""
            color: {GOLD};
            font-family: 'Courier New';
            font-size: 7px;
            letter-spacing: 4px;
            padding-left: 14px;
            padding-top: 2px;
        """)
        lay.addWidget(mark)
        lay.addStretch()

        self._status_lbl = QLabel("● STANDBY")
        self._status_lbl.setStyleSheet(f"""
            color: {CYAN};
            font-family: 'Courier New';
            font-size: 8px;
            letter-spacing: 2px;
        """)
        lay.addWidget(self._status_lbl)
        lay.addSpacing(24)

        self._clock_lbl = QLabel(datetime.now().strftime("%H:%M:%S"))
        self._clock_lbl.setStyleSheet(f"""
            color: {CYAN};
            font-family: 'Courier New';
            font-size: 11px;
            letter-spacing: 2px;
        """)
        lay.addWidget(self._clock_lbl)
        lay.addSpacing(20)

        clk = QTimer(self)
        clk.timeout.connect(lambda: self._clock_lbl.setText(
            datetime.now().strftime("%H:%M:%S")
        ))
        clk.start(1000)

        for label, slot, danger in [("—", self.showMinimized, False), ("✕", self.close, True)]:
            btn = QPushButton(label)
            btn.setFixedSize(28, 22)
            col = DANGER if danger else TEXT_DIM
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {col};
                    border: 1px solid {BORDER};
                    border-radius: 2px;
                    font-family: 'Courier New';
                    font-size: 10px;
                }}
                QPushButton:hover {{ border-color: {col}; color: {col}; }}
            """)
            btn.clicked.connect(slot)
            lay.addWidget(btn)
            lay.addSpacing(3)

        return bar

    def _make_input_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(54)
        bar.setStyleSheet(f"background: {PANEL_BG};")

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(10)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Type a command  —  or say  ' jarvis '  to use voice ...")
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: {BG};
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 2px;
                padding: 4px 12px;
                font-family: 'Courier New';
                font-size: 10px;
                letter-spacing: 1px;
            }}
            QLineEdit:focus {{
                border: 1px solid {CYAN};
            }}
            QLineEdit::placeholder {{
                color: {TEXT_DIM};
            }}
        """)
        self._input.returnPressed.connect(self._submit)
        lay.addWidget(self._input)

        send = QPushButton("SEND")
        send.setFixedSize(72, 32)
        send.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {CYAN};
                border: 1px solid {CYAN};
                border-radius: 2px;
                font-family: 'Courier New';
                font-size: 9px;
                letter-spacing: 3px;
            }}
            QPushButton:hover   {{ background: {BORDER}; }}
            QPushButton:pressed {{ background: {CYAN}; color: {BG}; }}
        """)
        send.clicked.connect(self._submit)
        lay.addWidget(send)

        return bar

    def _hline(self) -> QFrame:
        f = QFrame()
        f.setFixedHeight(1)
        f.setStyleSheet(f"background: {BORDER};")
        return f

    def _vline(self) -> QFrame:
        f = QFrame()
        f.setFixedWidth(1)
        f.setStyleSheet(f"background: {BORDER};")
        return f

    # ── Signal Connections ────────────────────────────────────────────────────

    def _connect_signals(self):
        self.signals.state_changed.connect(self._on_state)
        self.signals.user_spoke.connect(self._on_user)
        self.signals.jarvis_token.connect(self._on_token)
        self.signals.jarvis_done.connect(self._on_done)

    def _on_state(self, s: str):
        self._reactor.set_state(s)
        cols = {
            State.SLEEP:  CYAN,
            State.LISTEN: CYAN_G,
            State.THINK:  "#00aaff",
            State.SPEAK:  CYAN,
        }
        col = cols.get(s, CYAN)
        self._status_lbl.setText(f"● {s}")
        self._status_lbl.setStyleSheet(f"""
            color: {col};
            font-family: 'Courier New';
            font-size: 8px;
            letter-spacing: 2px;
        """)
        # Voice wave only during listening
        self._voice_wave.setVisible(s == State.LISTEN)
        # Typing dots during processing
        if s == State.THINK:
            self._conv.show_thinking()
        elif s in (State.SLEEP, State.LISTEN):
            self._conv.hide_thinking()

    def _on_user(self, text: str):
        self._conv.add_user(text)

    def _on_token(self, token: str):
        if not self._responding:
            self._responding = True
            self._conv.start_jarvis()
        self._conv.append_token(token)

    def _on_done(self):
        self._responding = False
        self._conv.finalize()

    # ── Input Submission ──────────────────────────────────────────────────────

    def _submit(self):
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        if self.on_text_submitted:
            self.on_text_submitted(text)

    # ── Window Dragging ───────────────────────────────────────────────────────

    def _bar_press(self, e: QMouseEvent):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def _bar_drag(self, e: QMouseEvent):
        if self._drag_pos and e.buttons() == Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def _bar_release(self, _):
        self._drag_pos = None

    # ── Keyboard Shortcuts ────────────────────────────────────────────────────

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key.Key_Escape:
            self.showMinimized()
        elif e.key() == Qt.Key.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _center(self):
        screen = QApplication.primaryScreen().geometry()
        self.move(
            (screen.width()  - self.width())  // 2,
            (screen.height() - self.height()) // 2,
        )
