"""
J.A.R.V.I.S. — Notifications Plugin
Send desktop toast notifications and announce them via Jarvis.
Reading Windows notification history requires elevated permissions;
this module handles sending them instead (which is fully supported).
"""

import subprocess


class NotificationsPlugin:

    @staticmethod
    def send_toast(title: str, message: str) -> str:
        """Send a Windows 10/11 desktop notification balloon."""
        try:
            # win10toast is cleaner if available
            try:
                from win10toast import ToastNotifier  # type: ignore
                toaster = ToastNotifier()
                toaster.show_toast(title, message, duration=6, threaded=True)
                return f"Desktop notification sent: '{title}', sir."
            except ImportError:
                pass

            # PowerShell fallback (works on all Windows 10/11 without extra libs)
            clean_title   = title.replace("'", "")
            clean_message = message.replace("'", "")
            ps = f"""
Add-Type -AssemblyName System.Windows.Forms
$notify = New-Object System.Windows.Forms.NotifyIcon
$notify.Icon    = [System.Drawing.SystemIcons]::Information
$notify.Visible = $true
$notify.ShowBalloonTip(6000, '{clean_title}', '{clean_message}', [System.Windows.Forms.ToolTipIcon]::Info)
Start-Sleep -Seconds 7
$notify.Dispose()
"""
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps]
            )
            return f"Desktop notification sent: '{title}', sir."
        except Exception as e:
            return f"Notification send failed: {e}"

    @staticmethod
    def get_system_alerts() -> str:
        """Check for high CPU, low battery, or low disk and return alerts."""
        import psutil
        alerts = []

        cpu = psutil.cpu_percent(interval=1)
        if cpu > 85:
            alerts.append(f"CPU is running at {cpu:.0f}% — quite warm, sir.")

        ram = psutil.virtual_memory()
        if ram.percent > 88:
            alerts.append(f"RAM usage is at {ram.percent:.0f}%. You may want to close some applications.")

        disk = psutil.disk_usage("C:\\")
        if disk.percent > 90:
            alerts.append(f"Disk C: is {disk.percent:.0f}% full. Storage is running low.")

        battery = psutil.sensors_battery()
        if battery and not battery.power_plugged and battery.percent < 20:
            alerts.append(f"Battery is at {battery.percent:.0f}% and unplugged. I'd recommend charging soon, sir.")

        return " ".join(alerts) if alerts else "All system metrics are nominal, sir."
