"""
J.A.R.V.I.S. — System Control  (Full Edition)
Complete Windows automation suite:
  • Screenshots, keyboard & mouse automation
  • Power management: lock / shutdown / restart
  • Volume control (mute, up, down, set)
  • Brightness control (screen-brightness-control + WMI fallback)
  • Wi-Fi control (netsh)
  • Bluetooth control (PowerShell PnP)
  • Media playback: play/pause, next, previous, stop
  • Application launcher & process killer
  • Folder & URL opener in Explorer / browser
  • Real-time system stats (CPU, RAM, disk, battery)
"""

import json
import os
import subprocess
import ctypes
import time
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Optional

import psutil
import pyautogui

pyautogui.FAILSAFE = True

# ── Optional: screen-brightness-control ──────────────────────────────────────
try:
    import screen_brightness_control as sbc  # type: ignore
    _SBC_AVAILABLE = True
except ImportError:
    _SBC_AVAILABLE = False


class SystemControl:

    # ── Screen & Input ────────────────────────────────────────────────────────

    @staticmethod
    def take_screenshot(filepath: Optional[str] = None) -> str:
        if not filepath:
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            os.makedirs(desktop, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(desktop, f"screenshot_{ts}.png")
        pyautogui.screenshot().save(filepath)
        return f"Screenshot saved to your Desktop as {os.path.basename(filepath)}, sir."

    @staticmethod
    def type_text(text: str) -> str:
        time.sleep(0.5)
        pyautogui.write(text, interval=0.04)
        return "Text typed successfully, sir."

    @staticmethod
    def press_hotkey(*keys: str) -> str:
        pyautogui.hotkey(*keys)
        return f"Hotkey {'+'.join(keys)} executed, sir."

    @staticmethod
    def press_key(key: str) -> str:
        pyautogui.press(key)
        return f"Key '{key}' pressed, sir."

    # ── Power Management ──────────────────────────────────────────────────────

    @staticmethod
    def lock_computer() -> str:
        ctypes.windll.user32.LockWorkStation()
        return "Workstation locked, sir."

    @staticmethod
    def shutdown_computer(delay: int = 30) -> str:
        subprocess.run(["shutdown", "/s", "/t", str(delay)], shell=False)
        return f"Shutdown sequence initiated. System will power down in {delay} seconds, sir."

    @staticmethod
    def restart_computer(delay: int = 30) -> str:
        subprocess.run(["shutdown", "/r", "/t", str(delay)], shell=False)
        return f"Restarting in {delay} seconds, sir."

    @staticmethod
    def cancel_shutdown() -> str:
        subprocess.run(["shutdown", "/a"], shell=False)
        return "Shutdown sequence aborted, sir."

    @staticmethod
    def sleep_computer() -> str:
        """Put the PC into sleep / suspend state."""
        try:
            # rundll32 approach works on all Windows versions
            subprocess.Popen(
                ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
                shell=False,
            )
            return "Going to sleep now, sir. Good night."
        except Exception as e:
            return f"Sleep command failed: {e}"

    @staticmethod
    def hibernate_computer() -> str:
        """Hibernate the PC (saves RAM to disk, full power off)."""
        try:
            subprocess.run(["shutdown", "/h"], shell=False)
            return "Hibernate initiated, sir. System will save state and shut down."
        except Exception as e:
            return f"Hibernate failed: {e}. Hibernation may be disabled on this system."

    # ── Volume Control ────────────────────────────────────────────────────────

    @staticmethod
    def set_volume(level: int) -> str:
        level = max(0, min(100, level))
        try:
            from ctypes import cast, POINTER  # noqa
            from comtypes import CLSCTX_ALL  # type: ignore
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(level / 100.0, None)
            return f"Volume set to {level}%, sir."
        except Exception:
            pass
        try:
            ps = (
                f"$wsh = New-Object -ComObject WScript.Shell; "
                f"1..50 | ForEach-Object {{ $wsh.SendKeys([char]174) }}; "
                f"1..{level // 2} | ForEach-Object {{ $wsh.SendKeys([char]175) }}"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=10)
            return f"Volume adjusted to approximately {level}%, sir."
        except Exception as e:
            return f"Volume adjustment failed: {e}"

    @staticmethod
    def volume_up(steps: int = 5) -> str:
        for _ in range(steps):
            pyautogui.press("volumeup")
        return f"Volume increased, sir."

    @staticmethod
    def volume_down(steps: int = 5) -> str:
        for _ in range(steps):
            pyautogui.press("volumedown")
        return f"Volume decreased, sir."

    @staticmethod
    def mute_toggle() -> str:
        pyautogui.press("volumemute")
        return "Volume toggled mute/unmute, sir."

    # ── Brightness Control ────────────────────────────────────────────────────

    @staticmethod
    def set_brightness(level: int) -> str:
        level = max(0, min(100, level))
        if _SBC_AVAILABLE:
            try:
                sbc.set_brightness(level)
                return f"Brightness set to {level}%, sir."
            except Exception:
                pass
        try:
            ps = (
                f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
                f".WmiSetBrightness(1, {level})"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=10)
            return f"Brightness set to {level}%, sir."
        except Exception as e:
            return (
                f"Brightness control failed: {e}. "
                "Your display driver may not support software brightness control, sir."
            )

    @staticmethod
    def get_brightness() -> str:
        if _SBC_AVAILABLE:
            try:
                val = sbc.get_brightness(display=0)
                level = val[0] if isinstance(val, list) else val
                return f"Current screen brightness is {level}%, sir."
            except Exception:
                pass
        try:
            ps = "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness"
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=10,
            )
            val = result.stdout.strip()
            return f"Current brightness is {val}%, sir." if val else "Unable to read brightness, sir."
        except Exception as e:
            return f"Brightness query failed: {e}"

    # ── Media Control ─────────────────────────────────────────────────────────

    @staticmethod
    def media_play_pause() -> str:
        pyautogui.press("playpause")
        return "Play/Pause toggled, sir."

    @staticmethod
    def media_next() -> str:
        pyautogui.press("nexttrack")
        return "Skipped to next track, sir."

    @staticmethod
    def media_previous() -> str:
        pyautogui.press("prevtrack")
        return "Went back to previous track, sir."

    @staticmethod
    def media_stop() -> str:
        pyautogui.press("stop")
        return "Media stopped, sir."

    # ── Wi-Fi Control ─────────────────────────────────────────────────────────

    @staticmethod
    def wifi_on() -> str:
        try:
            subprocess.run(
                ["netsh", "interface", "set", "interface", "Wi-Fi", "enable"],
                capture_output=True, timeout=10,
            )
            return "Wi-Fi has been enabled, sir."
        except Exception as e:
            return f"Failed to enable Wi-Fi: {e}"

    @staticmethod
    def wifi_off() -> str:
        try:
            subprocess.run(
                ["netsh", "interface", "set", "interface", "Wi-Fi", "disable"],
                capture_output=True, timeout=10,
            )
            return "Wi-Fi has been disabled, sir."
        except Exception as e:
            return f"Failed to disable Wi-Fi: {e}"

    @staticmethod
    def wifi_status() -> str:
        try:
            result = subprocess.run(
                ["netsh", "wlan", "show", "interfaces"],
                capture_output=True, text=True, timeout=10,
            )
            output = result.stdout
            if not output.strip():
                return "No wireless interfaces detected, sir."
            info: dict = {}
            for line in output.strip().splitlines():
                if ":" in line:
                    k, _, v = line.partition(":")
                    info[k.strip()] = v.strip()
            state  = info.get("State", info.get("Status", "Unknown"))
            ssid   = info.get("SSID", "N/A")
            signal = info.get("Signal", "N/A")
            if "connected" in state.lower():
                return f"Wi-Fi is connected to '{ssid}' with signal strength {signal}, sir."
            return f"Wi-Fi is currently {state}, sir."
        except Exception as e:
            return f"Wi-Fi status check failed: {e}"

    # ── Bluetooth Control ─────────────────────────────────────────────────────

    @staticmethod
    def bluetooth_on() -> str:
        try:
            ps = """
$bt = Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue
if ($bt) {
    $bt | Enable-PnpDevice -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "enabled"
} else { Write-Output "not_found" }
"""
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=20,
            )
            out = result.stdout.lower()
            if "not_found" in out:
                return "No Bluetooth adapter found on this system, sir."
            return "Bluetooth enabled, sir."
        except Exception as e:
            return f"Failed to enable Bluetooth: {e}"

    @staticmethod
    def bluetooth_off() -> str:
        try:
            ps = """
$bt = Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue
if ($bt) {
    $bt | Disable-PnpDevice -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "disabled"
} else { Write-Output "not_found" }
"""
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=20,
            )
            out = result.stdout.lower()
            if "not_found" in out:
                return "No Bluetooth adapter found on this system, sir."
            return "Bluetooth disabled, sir."
        except Exception as e:
            return f"Failed to disable Bluetooth: {e}"

    @staticmethod
    def bluetooth_status() -> str:
        try:
            ps = "Get-PnpDevice -Class Bluetooth | Select-Object Status, FriendlyName | ConvertTo-Json"
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=10,
            )
            raw = result.stdout.strip()
            if not raw or raw == "null":
                return "No Bluetooth adapter detected, sir."
            data = json.loads(raw)
            if isinstance(data, dict):
                data = [data]
            lines = [f"{d.get('FriendlyName','Unknown')}: {d.get('Status','Unknown')}" for d in data[:6]]
            return "Bluetooth — " + "; ".join(lines)
        except Exception as e:
            return f"Bluetooth status check failed: {e}"

    # ── Application Launcher & Killer ─────────────────────────────────────────

    _APP_MAP: dict = {
        "chrome": "chrome", "google chrome": "chrome",
        "firefox": "firefox", "edge": "msedge", "microsoft edge": "msedge",
        "notepad": "notepad", "calculator": "calc",
        "file explorer": "explorer", "explorer": "explorer",
        "task manager": "taskmgr", "cmd": "cmd", "command prompt": "cmd",
        "terminal": "wt", "windows terminal": "wt",
        "powershell": "powershell", "vs code": "code", "vscode": "code",
        "visual studio code": "code", "spotify": "spotify",
        "word": "winword", "excel": "excel", "powerpoint": "powerpnt",
        "paint": "mspaint", "snipping tool": "snippingtool",
        "settings": "ms-settings:", "control panel": "control",
        "camera": "microsoft.windows.camera:", "calendar": "outlookcal:",
        "mail": "outlookmail:", "maps": "bingmaps:", "store": "ms-windows-store:",
        "discord": "discord", "slack": "slack", "zoom": "zoom",
        "teams": "teams", "microsoft teams": "teams",
        "vlc": "vlc", "notepad++": "notepad++",
        "whatsapp": "whatsapp:", "telegram": "telegram",
        "brave": "brave", "opera": "opera",
    }

    _PROCESS_MAP: dict = {
        "chrome": "chrome.exe", "google chrome": "chrome.exe",
        "firefox": "firefox.exe", "edge": "msedge.exe",
        "microsoft edge": "msedge.exe", "notepad": "notepad.exe",
        "spotify": "spotify.exe", "discord": "discord.exe",
        "slack": "slack.exe", "zoom": "zoom.exe", "teams": "teams.exe",
        "vlc": "vlc.exe", "word": "winword.exe", "excel": "excel.exe",
        "powerpoint": "powerpnt.exe", "paint": "mspaint.exe",
        "vs code": "code.exe", "vscode": "code.exe",
        "visual studio code": "code.exe", "brave": "brave.exe",
        "opera": "opera.exe", "task manager": "taskmgr.exe",
        "calculator": "calculatorapp.exe",
    }

    @classmethod
    def open_application(cls, app_name: str) -> str:
        key     = app_name.lower().strip()
        command = cls._APP_MAP.get(key, key)
        try:
            if command.endswith(":"):
                os.startfile(command)
            else:
                subprocess.Popen(command, shell=True)
            return f"Opening {app_name} for you, sir."
        except Exception:
            return (
                f"I couldn't locate '{app_name}', sir. "
                "It may not be installed, or I may need the exact executable name."
            )

    @classmethod
    def close_application(cls, app_name: str) -> str:
        key          = app_name.lower().strip()
        process_name = cls._PROCESS_MAP.get(key, f"{key}.exe" if not key.endswith(".exe") else key)
        try:
            result = subprocess.run(
                ["taskkill", "/f", "/im", process_name],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                return f"{app_name} has been closed, sir."
            # Try raw key
            result2 = subprocess.run(
                ["taskkill", "/f", "/im", key],
                capture_output=True, text=True,
            )
            if result2.returncode == 0:
                return f"{app_name} has been closed, sir."
            return f"No running instance of '{app_name}' was found, sir."
        except Exception as e:
            return f"Failed to close {app_name}: {e}"

    @staticmethod
    def list_running_apps() -> str:
        _NOISE = {
            "system", "svchost", "lsass", "winlogon", "csrss", "wininit",
            "services", "smss", "dwm", "conhost", "taskhostw", "sihost",
            "ctfmon", "fontdrvhost", "spoolsv", "audiodg", "searchindexer",
            "registry", "runtimebroker", "securityhealthservice", "msmpeng",
            "antimalware", "wuauclt", "msiexec", "dllhost", "backgroundtaskhost",
        }
        try:
            seen, apps = set(), []
            for proc in psutil.process_iter(["name", "status"]):
                name = proc.info["name"].lower().replace(".exe", "")
                if name in seen or any(n in name for n in _NOISE):
                    continue
                if proc.info["status"] == "running":
                    seen.add(name)
                    apps.append(proc.info["name"])
            if not apps:
                return "No notable applications are currently running, sir."
            return "Currently running: " + ", ".join(sorted(apps)[:25])
        except Exception as e:
            return f"Could not retrieve running apps: {e}"

    @staticmethod
    def kill_process(name_or_pid: str) -> str:
        """Kill a process by name or PID — more powerful than close_application."""
        target = name_or_pid.strip()
        try:
            # Kill by PID
            if target.isdigit():
                pid    = int(target)
                result = subprocess.run(
                    ["taskkill", "/f", "/pid", str(pid)],
                    capture_output=True, text=True,
                )
                if result.returncode == 0:
                    return f"Process {pid} terminated, sir."
                return f"Could not kill PID {pid}: {result.stderr.strip()}"

            # Kill by name (add .exe if missing)
            name = target if target.lower().endswith(".exe") else f"{target}.exe"
            result = subprocess.run(
                ["taskkill", "/f", "/im", name],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                return f"All instances of '{target}' terminated, sir."
            # Try without .exe
            result2 = subprocess.run(
                ["taskkill", "/f", "/im", target],
                capture_output=True, text=True,
            )
            if result2.returncode == 0:
                return f"All instances of '{target}' terminated, sir."
            return f"No process named '{target}' found. Use list_running_apps to see active processes, sir."
        except Exception as e:
            return f"Kill process failed: {e}"

    @staticmethod
    def get_top_processes(count: int = 10, sort_by: str = "memory") -> str:
        """List the top resource-consuming processes (RAM hogs or CPU hogs)."""
        sort_by = sort_by.lower().strip()
        try:
            procs = []
            for p in psutil.process_iter(["name", "pid", "cpu_percent",
                                           "memory_info", "status"]):
                try:
                    if p.info["status"] in ("zombie", "dead"):
                        continue
                    mem  = p.info["memory_info"].rss if p.info["memory_info"] else 0
                    cpu  = p.info["cpu_percent"] or 0
                    procs.append({
                        "name": p.info["name"],
                        "pid":  p.info["pid"],
                        "cpu":  cpu,
                        "mem":  mem,
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            if sort_by in ("cpu", "cpu_percent"):
                procs.sort(key=lambda x: x["cpu"], reverse=True)
                header = f"Top {count} CPU-consuming processes:"
            else:
                procs.sort(key=lambda x: x["mem"], reverse=True)
                header = f"Top {count} memory-consuming processes:"

            lines = [header]
            for p in procs[:count]:
                mem_mb = p["mem"] / 1024 / 1024
                cpu    = p["cpu"]
                lines.append(
                    f"  {p['name']:<32} PID {p['pid']:<7} "
                    f"RAM {mem_mb:>7.1f} MB   CPU {cpu:>5.1f}%"
                )
            return "\n".join(lines)
        except Exception as e:
            return f"Could not retrieve process list: {e}"

    # ── Folder & URL ──────────────────────────────────────────────────────────

    _FOLDER_MAP: dict = {
        "desktop":      os.path.join(os.path.expanduser("~"), "Desktop"),
        "downloads":    os.path.join(os.path.expanduser("~"), "Downloads"),
        "documents":    os.path.join(os.path.expanduser("~"), "Documents"),
        "pictures":     os.path.join(os.path.expanduser("~"), "Pictures"),
        "music":        os.path.join(os.path.expanduser("~"), "Music"),
        "videos":       os.path.join(os.path.expanduser("~"), "Videos"),
        "home":         os.path.expanduser("~"),
        "temp":         os.environ.get("TEMP", "C:\\Windows\\Temp"),
        "c drive":      "C:\\",
        "c:":           "C:\\",
        "program files": "C:\\Program Files",
    }

    @classmethod
    def open_folder(cls, folder_path: str) -> str:
        key      = folder_path.lower().strip()
        resolved = cls._FOLDER_MAP.get(key, folder_path)
        try:
            if os.path.exists(resolved):
                subprocess.Popen(["explorer", os.path.normpath(resolved)])
                return f"Opening {folder_path} in File Explorer, sir."
            return f"The path '{folder_path}' doesn't exist, sir. Double-check the directory name."
        except Exception as e:
            return f"Folder open failed: {e}"

    @staticmethod
    def open_url(url: str) -> str:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        try:
            webbrowser.open(url)
            return f"Opening {url} in your browser, sir."
        except Exception as e:
            return f"Failed to open URL: {e}"

    @staticmethod
    def web_search_browser(query: str) -> str:
        url = "https://www.google.com/search?q=" + urllib.parse.quote(query)
        webbrowser.open(url)
        return f"Searching for '{query}' in your browser, sir."

    # ── System Information ────────────────────────────────────────────────────

    @staticmethod
    def get_system_info() -> str:
        cpu  = psutil.cpu_percent(interval=1)
        ram  = psutil.virtual_memory()
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        lines = [
            f"CPU Usage    : {cpu:.1f}%",
            f"RAM          : {ram.percent:.1f}% used  "
            f"({ram.used / 1024**3:.1f} GB / {ram.total / 1024**3:.1f} GB)",
            f"Disk (C:)    : {disk.percent:.1f}% used  "
            f"({disk.used / 1024**3:.1f} GB / {disk.total / 1024**3:.1f} GB)",
        ]
        battery = psutil.sensors_battery()
        if battery:
            status = "charging" if battery.power_plugged else "on battery"
            lines.append(f"Battery      : {battery.percent:.0f}%  ({status})")
        return "\n".join(lines)

    @staticmethod
    def get_current_datetime() -> str:
        return datetime.now().strftime("It is %I:%M %p on %A, %B %d, %Y.")

    @staticmethod
    def get_clipboard() -> str:
        """Read text currently in the Windows clipboard."""
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                capture_output=True, text=True, timeout=5,
            )
            text = result.stdout.strip()
            if text:
                # Truncate if extremely long
                preview = text[:400] + ("..." if len(text) > 400 else "")
                return f"Clipboard contains: {preview}"
            return "The clipboard is empty, sir."
        except Exception as e:
            return f"Could not read clipboard: {e}"

