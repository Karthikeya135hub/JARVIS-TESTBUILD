"""
J.A.R.V.I.S. — PC Diagnostics
Full system health check: CPU, RAM, GPU, disk health (SMART), temperatures,
battery, uptime, and recent Windows system errors/warnings.
"""

import os
import subprocess
from datetime import datetime


class Diagnostics:

    @staticmethod
    def run_full() -> str:
        """Comprehensive PC health report."""
        sections = [
            f"PC DIAGNOSTICS — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 52,
        ]

        # ── CPU, RAM, Uptime ─────────────────────────────────────────────────
        try:
            import psutil

            cpu_pct    = psutil.cpu_percent(interval=1)
            cpu_count  = psutil.cpu_count(logical=True)
            phys_cores = psutil.cpu_count(logical=False)
            cpu_freq   = psutil.cpu_freq()
            ram        = psutil.virtual_memory()
            swap       = psutil.swap_memory()

            boot_time   = datetime.fromtimestamp(psutil.boot_time())
            uptime_secs = (datetime.now() - boot_time).total_seconds()
            uptime_h    = int(uptime_secs // 3600)
            uptime_m    = int((uptime_secs % 3600) // 60)

            lines = [
                "",
                "── CPU & Memory ──",
                f"CPU Usage    : {cpu_pct:.1f}%  "
                f"({phys_cores} physical / {cpu_count} logical cores)",
            ]
            if cpu_freq:
                lines.append(
                    f"CPU Freq     : {cpu_freq.current:.0f} MHz  "
                    f"(max {cpu_freq.max:.0f} MHz)"
                )
            lines += [
                f"RAM          : {ram.percent:.1f}% used  "
                f"({ram.used / 1024**3:.1f} / {ram.total / 1024**3:.1f} GB)",
                f"Available RAM: {ram.available / 1024**3:.1f} GB free",
            ]
            if swap.total > 0:
                lines.append(
                    f"Page File    : {swap.percent:.1f}% used  "
                    f"({swap.used / 1024**3:.2f} / {swap.total / 1024**3:.2f} GB)"
                )
            lines.append(f"Uptime       : {uptime_h}h {uptime_m}m (since {boot_time.strftime('%b %d %H:%M')})")

            sections.append("\n".join(lines))
        except Exception as e:
            sections.append(f"\n── CPU & Memory ──\nCheck failed: {e}")

        # ── Disk Usage & SMART ───────────────────────────────────────────────
        try:
            import psutil

            disk_lines = ["", "── Disk Health ──"]
            for part in psutil.disk_partitions():
                if part.fstype in ("NTFS", "FAT32", "exFAT", "ReFS"):
                    try:
                        usage = psutil.disk_usage(part.mountpoint)
                        status = "⚠ LOW" if usage.percent > 90 else "OK"
                        disk_lines.append(
                            f"{part.device:<8} {usage.percent:.1f}% used  "
                            f"({usage.used / 1024**3:.1f} / {usage.total / 1024**3:.1f} GB)  "
                            f"[{status}]"
                        )
                    except Exception:
                        pass

            # SMART status via wmic
            try:
                result = subprocess.run(
                    ["wmic", "diskdrive", "get", "model,status,size", "/format:csv"],
                    capture_output=True, text=True, timeout=10,
                )
                lines_raw = [
                    l.strip() for l in result.stdout.strip().splitlines()
                    if l.strip() and not l.strip().startswith("Node")
                ]
                if lines_raw:
                    disk_lines.append("SMART Status (via wmic):")
                    for row in lines_raw[:5]:
                        parts = row.split(",")
                        if len(parts) >= 3:
                            model  = parts[1].strip() if len(parts) > 1 else "?"
                            size   = parts[3].strip() if len(parts) > 3 else "?"
                            status = parts[2].strip() if len(parts) > 2 else "?"
                            if model:
                                try:
                                    size_gb = f"{int(size) // 1024**3:.0f} GB" if size.isdigit() else size
                                except Exception:
                                    size_gb = size
                                disk_lines.append(f"  {model[:40]}  {size_gb}  Status: {status}")
            except Exception:
                pass

            sections.append("\n".join(disk_lines))
        except Exception as e:
            sections.append(f"\n── Disk ──\nCheck failed: {e}")

        # ── GPU ──────────────────────────────────────────────────────────────
        try:
            import pynvml
            pynvml.nvmlInit()
            count      = pynvml.nvmlDeviceGetCount()
            gpu_lines  = ["", "── GPU ──"]
            for i in range(count):
                h    = pynvml.nvmlDeviceGetHandleByIndex(i)
                name = pynvml.nvmlDeviceGetName(h)
                temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
                util = pynvml.nvmlDeviceGetUtilizationRates(h)
                mem  = pynvml.nvmlDeviceGetMemoryInfo(h)
                temp_warn = " ⚠ HOT" if temp > 85 else ""
                try:
                    fan = f"{pynvml.nvmlDeviceGetFanSpeed(h)}%"
                except Exception:
                    fan = "N/A"
                gpu_lines.append(
                    f"{name}: {temp}°C{temp_warn} | Load {util.gpu}% | "
                    f"VRAM {mem.used // 1024**2}/{mem.total // 1024**2} MB | Fan {fan}"
                )
            sections.append("\n".join(gpu_lines))
        except ImportError:
            sections.append("\n── GPU ──\npynvml not installed (run: pip install pynvml)")
        except Exception:
            sections.append("\n── GPU ──\nNo NVIDIA GPU detected or driver issue.")

        # ── Battery ──────────────────────────────────────────────────────────
        try:
            import psutil
            batt = psutil.sensors_battery()
            if batt:
                status   = "CHARGING" if batt.power_plugged else "ON BATTERY"
                secs     = batt.secsleft
                time_str = ""
                if secs and secs > 0 and not batt.power_plugged:
                    h, m     = divmod(secs // 60, 60)
                    time_str = f" — ~{h}h {m}m remaining"
                batt_level = batt.percent
                warn = " ⚠ LOW" if batt_level < 15 and not batt.power_plugged else ""
                sections.append(
                    f"\n── Battery ──\n{batt_level:.0f}% [{status}]{time_str}{warn}"
                )
        except Exception:
            pass

        # ── Recent Windows System Errors ─────────────────────────────────────
        try:
            ps = (
                "Get-WinEvent -LogName System -MaxEvents 5 -ErrorAction SilentlyContinue "
                "| Where-Object { $_.LevelDisplayName -in @('Error','Warning') } "
                "| Select-Object TimeCreated,LevelDisplayName,ProviderName,Message "
                "| Format-List | Out-String -Width 120"
            )
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=15,
            )
            output = result.stdout.strip()
            if output:
                # Truncate messages to keep output readable
                lines     = output.splitlines()
                truncated = "\n".join(lines[:40])
                sections.append(
                    f"\n── Recent System Events (last 5 errors/warnings) ──\n{truncated}"
                )
        except Exception:
            pass

        return "\n".join(sections)

    @staticmethod
    def quick_health() -> str:
        """Fast one-liner system status — CPU, RAM, disk, battery, GPU."""
        try:
            import psutil

            cpu  = psutil.cpu_percent(interval=0.5)
            ram  = psutil.virtual_memory()
            disk = psutil.disk_usage(os.path.abspath(os.sep))
            batt = psutil.sensors_battery()

            parts = [
                f"CPU {cpu:.0f}%",
                f"RAM {ram.percent:.0f}% ({ram.available / 1024**3:.1f} GB free)",
                f"Disk {disk.percent:.0f}% ({disk.free / 1024**3:.1f} GB free)",
            ]

            if batt:
                status = "charging" if batt.power_plugged else "battery"
                parts.append(f"Battery {batt.percent:.0f}% ({status})")

            try:
                import pynvml
                pynvml.nvmlInit()
                h    = pynvml.nvmlDeviceGetHandleByIndex(0)
                temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
                util = pynvml.nvmlDeviceGetUtilizationRates(h)
                parts.append(f"GPU {temp}°C / {util.gpu}% load")
            except Exception:
                pass

            alerts = []
            if cpu > 90:
                alerts.append("CPU is maxed out")
            if ram.percent > 90:
                alerts.append("RAM nearly full")
            if disk.percent > 90:
                alerts.append("Disk almost full")

            result = "System health — " + " | ".join(parts)
            if alerts:
                result += "\n⚠ Alerts: " + ", ".join(alerts)
            return result

        except Exception as e:
            return f"Quick health check failed: {e}"
