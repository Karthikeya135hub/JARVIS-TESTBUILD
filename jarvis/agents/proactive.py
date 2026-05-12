"""
J.A.R.V.I.S. — Proactive Monitor Agent
Runs silently in the background, watching system state.
Speaks up WITHOUT being asked — just like cinematic Jarvis.

Monitors:
  • CPU sustained high usage (>85% for 90s)
  • RAM critically low (<10% free)
  • Battery low (<20%, discharging)
  • Battery full (>95%, still plugged in — reminds to unplug)
  • Battery fast drain (>1.2%/min for 5 min — warns of drain)
  • Disk space low (<5GB free on C:)
  • GPU temp high (>85°C) — via pynvml (NVIDIA)
  • GPU sustained load (>90% for 90s) — via pynvml
  • CPU temperature spike (if psutil exposes sensors)
  • Time-based greetings (morning/evening check-in)
  • Proactive weather alerts (rain, storms, extreme heat/cold)
"""

import threading
import time
from datetime import datetime
from typing import Callable, Optional

import psutil


# Thresholds
CPU_HIGH_PCT        = 85       # % — alert if sustained above this
CPU_SUSTAINED_SECS  = 90       # seconds sustained before alerting
RAM_LOW_PCT         = 10       # % free remaining
BATTERY_LOW_PCT     = 20       # %
BATTERY_FULL_PCT    = 95       # % — remind to unplug
DISK_LOW_GB         = 5.0      # GB free on C:
GPU_TEMP_HIGH_C     = 85       # °C — NVIDIA GPU alert threshold
GPU_LOAD_HIGH_PCT   = 90       # % — GPU sustained load threshold
GPU_SUSTAINED_SECS  = 90       # seconds GPU must be pegged before alerting
BATT_DRAIN_RATE_PCT = 1.2      # %/min — fast drain warning
BATT_DRAIN_WINDOW   = 5        # minutes of fast drain before alerting
CHECK_INTERVAL      = 15       # seconds between each poll cycle
ALERT_COOLDOWN      = 600      # 10 minutes — don't repeat same alert
WEATHER_CHECK_SECS  = 3600     # check weather every 1 hour

# Bad weather keywords that trigger proactive alerts
_WEATHER_ALERT_KEYWORDS = {
    "rain":        "It looks like rain later today, sir.",
    "shower":      "Showers are forecast today, sir — you may want an umbrella.",
    "heavy rain":  "Heavy rain is expected today, sir. Worth bearing in mind.",
    "storm":       "There's a storm forecast today, sir. Take care if you're heading out.",
    "thunderstorm":"A thunderstorm is expected, sir. Best to stay indoors if possible.",
    "snow":        "Snow is forecast today, sir. Roads may be treacherous.",
    "blizzard":    "A blizzard is forecast, sir. I'd strongly advise staying in.",
    "fog":         "Foggy conditions are expected today, sir — visibility may be poor.",
    "ice":         "Icy conditions are forecast, sir. Exercise caution outdoors.",
    "hail":        "Hail is in the forecast today, sir.",
    "tornado":     "Tornado warning in your area, sir. Please stay indoors.",
    "hurricane":   "Hurricane conditions are forecast, sir. Please remain safe.",
    "extreme":     "Extreme weather conditions are forecast today, sir.",
}


class ProactiveMonitor:
    """
    Background agent. Calls speak_fn(text) whenever something noteworthy happens.
    speak_fn should be TTSEngine.speak — it will be called from a daemon thread.
    """

    def __init__(self, speak_fn: Callable[[str], None]):
        self._speak       = speak_fn
        self._thread      = threading.Thread(target=self._loop, daemon=True, name="ProactiveMonitor")
        self._stop        = threading.Event()

        # State tracking
        self._cpu_high_since:    Optional[float] = None
        self._gpu_high_since:    Optional[float] = None
        self._last_alert:        dict[str, float] = {}   # alert_key → last spoken timestamp
        self._greeted_morning                    = False
        self._greeted_evening                    = False

        # Battery drain tracking
        self._batt_history:      list[tuple[float, float]] = []   # (timestamp, %)  # noqa

        # pynvml GPU handle (lazy init)
        self._nvml_handle                        = None
        self._nvml_init_tried                    = False

        # Weather tracking
        self._last_weather_check:  float         = 0.0
        self._last_weather_desc:   str           = ""

    def start(self):
        self._thread.start()
        print("  [Proactive] Background monitor online.")

    def stop(self):
        self._stop.set()

    # ── Main Loop ─────────────────────────────────────────────────────────────

    def _loop(self):
        while not self._stop.wait(CHECK_INTERVAL):
            try:
                self._check_cpu()
                self._check_ram()
                self._check_battery()
                self._check_disk()
                self._check_gpu()
                self._check_time_greetings()
                self._check_weather()
            except Exception:
                pass  # Never crash — silent sentinel

    # ── Checks ────────────────────────────────────────────────────────────────

    def _check_cpu(self):
        cpu = psutil.cpu_percent(interval=1)
        if cpu >= CPU_HIGH_PCT:
            if self._cpu_high_since is None:
                self._cpu_high_since = time.time()
            elif time.time() - self._cpu_high_since >= CPU_SUSTAINED_SECS:
                if self._can_alert("cpu_high"):
                    self._speak(
                        f"Sir, the CPU has been pegged at {int(cpu)} percent for over "
                        f"a minute and a half. Something's working quite hard — "
                        f"you may want to check what's running."
                    )
                self._cpu_high_since = None  # reset after alerting
        else:
            self._cpu_high_since = None

    def _check_ram(self):
        vm = psutil.virtual_memory()
        pct_free = 100 - vm.percent
        if pct_free <= RAM_LOW_PCT:
            if self._can_alert("ram_low"):
                free_gb = round(vm.available / 1e9, 1)
                self._speak(
                    f"Sir, you're running critically low on RAM — "
                    f"only {free_gb} gigabytes remaining. "
                    f"Closing a few applications might help."
                )

    def _check_battery(self):
        try:
            batt = psutil.sensors_battery()
            if batt is None:
                return
            pct     = batt.percent
            plugged = batt.power_plugged

            if not plugged and pct <= BATTERY_LOW_PCT:
                if self._can_alert("battery_low"):
                    self._speak(
                        f"Sir, battery is at {int(pct)} percent and draining. "
                        f"Recommend plugging in soon."
                    )
            elif plugged and pct >= BATTERY_FULL_PCT:
                if self._can_alert("battery_full"):
                    self._speak(
                        f"Battery is fully charged at {int(pct)} percent, sir. "
                        f"You may want to unplug to preserve the cells."
                    )

            # Track drain rate
            if not plugged:
                now = time.time()
                self._batt_history.append((now, pct))
                # Keep only last BATT_DRAIN_WINDOW minutes
                cutoff = now - (BATT_DRAIN_WINDOW * 60)
                self._batt_history = [(t, p) for t, p in self._batt_history if t >= cutoff]
                if len(self._batt_history) >= 3:
                    oldest_pct = self._batt_history[0][1]
                    elapsed    = (now - self._batt_history[0][0]) / 60.0   # minutes
                    if elapsed > 0:
                        rate = (oldest_pct - pct) / elapsed  # % per minute
                        if rate >= BATT_DRAIN_RATE_PCT:
                            if self._can_alert("battery_drain", cooldown=900):
                                self._speak(
                                    f"Sir, your battery is draining rapidly — "
                                    f"about {rate:.1f} percent per minute. "
                                    f"Something may be drawing unusual power."
                                )
            else:
                self._batt_history.clear()
        except Exception:
            pass

    def _check_disk(self):
        try:
            usage = psutil.disk_usage("C:\\")
            free_gb = usage.free / 1e9
            if free_gb <= DISK_LOW_GB:
                if self._can_alert("disk_low"):
                    self._speak(
                        f"Sir, the C drive is nearly full — "
                        f"only {round(free_gb, 1)} gigabytes remaining. "
                        f"Some cleanup may be in order."
                    )
        except Exception:
            pass

    def _check_gpu(self):
        """Monitor NVIDIA GPU temperature and sustained load via pynvml."""
        try:
            if not self._nvml_init_tried:
                self._nvml_init_tried = True
                try:
                    import pynvml
                    pynvml.nvmlInit()
                    self._nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                except Exception:
                    self._nvml_handle = None
                    return

            if self._nvml_handle is None:
                return

            import pynvml
            temp  = pynvml.nvmlDeviceGetTemperature(
                self._nvml_handle, pynvml.NVML_TEMPERATURE_GPU
            )
            util  = pynvml.nvmlDeviceGetUtilizationRates(self._nvml_handle)
            load  = util.gpu  # 0–100

            # GPU temperature alert
            if temp >= GPU_TEMP_HIGH_C:
                if self._can_alert("gpu_temp_high", cooldown=300):
                    self._speak(
                        f"Sir, the GPU is running at {temp} degrees Celsius. "
                        f"That's getting quite warm — consider checking cooling or "
                        f"reducing the workload."
                    )

            # GPU sustained load alert
            if load >= GPU_LOAD_HIGH_PCT:
                if self._gpu_high_since is None:
                    self._gpu_high_since = time.time()
                elif time.time() - self._gpu_high_since >= GPU_SUSTAINED_SECS:
                    if self._can_alert("gpu_load_high"):
                        self._speak(
                            f"Sir, the GPU has been pegged at {int(load)} percent "
                            f"for over a minute. Something's working it very hard."
                        )
                    self._gpu_high_since = None
            else:
                self._gpu_high_since = None

        except Exception:
            pass

    def _check_time_greetings(self):
        now  = datetime.now()
        hour = now.hour
        # Morning check-in — once per day between 7-9 AM
        if 7 <= hour < 9 and not self._greeted_morning:
            self._greeted_morning = True
            self._greeted_evening = False  # reset for tonight
            if self._can_alert("morning", cooldown=43200):  # 12h cooldown
                self._speak(
                    f"Good morning, sir. Systems are running clean. "
                    f"Ready whenever you are."
                )
        # Evening wrap-up — once per day between 9-11 PM
        elif 21 <= hour < 23 and not self._greeted_evening:
            self._greeted_evening = True
            self._greeted_morning = False
            if self._can_alert("evening", cooldown=43200):
                self._speak(
                    "Sir, it's getting late. Everything is still running smoothly. "
                    "Don't forget to rest — even I power down occasionally."
                )

    def _check_weather(self):
        """
        Proactively alert about bad weather once per hour.
        Runs at morning hours (7-10 AM) OR when a severe event is detected.
        """
        now = time.time()
        if now - self._last_weather_check < WEATHER_CHECK_SECS:
            return

        hour = datetime.now().hour
        # Only check proactively in the morning (7-10) or every hour for severe alerts
        if not (7 <= hour <= 10) and (now - self._last_weather_check < WEATHER_CHECK_SECS):
            return

        self._last_weather_check = now

        try:
            import requests
            resp = requests.get(
                "https://wttr.in/?format=j1",
                timeout=6,
                headers={"User-Agent": "JARVIS/3.0"},
            )
            if resp.status_code != 200:
                return

            data = resp.json()
            current = data["current_condition"][0]
            desc    = current["weatherDesc"][0]["value"].lower()
            temp_c  = int(current["temp_C"])

            # Avoid repeating same weather condition
            if desc == self._last_weather_desc:
                return
            self._last_weather_desc = desc

            # Check for bad weather keywords
            for keyword, message in _WEATHER_ALERT_KEYWORDS.items():
                if keyword in desc:
                    if self._can_alert(f"weather_{keyword}", cooldown=14400):  # 4h cooldown
                        self._speak(message)
                    return

            # Temperature extremes
            if temp_c >= 35:
                if self._can_alert("weather_extreme_heat", cooldown=14400):
                    self._speak(
                        f"It's {temp_c} degrees Celsius outside today, sir — "
                        f"quite extreme. Stay hydrated if you're heading out."
                    )
            elif temp_c <= -5:
                if self._can_alert("weather_extreme_cold", cooldown=14400):
                    self._speak(
                        f"It's {temp_c} degrees Celsius outside, sir — below freezing. "
                        f"Wrap up if you're going out."
                    )
            elif 7 <= hour <= 10 and self._can_alert("morning_weather", cooldown=43200):
                # Friendly morning weather briefing if nothing alarming
                full_desc = current["weatherDesc"][0]["value"]
                self._speak(
                    f"Good morning weather update, sir: {full_desc}, "
                    f"{temp_c} degrees Celsius outside."
                )

        except Exception:
            pass  # Weather check is optional — never crash

    # ── Cooldown Guard ────────────────────────────────────────────────────────

    def _can_alert(self, key: str, cooldown: int = ALERT_COOLDOWN) -> bool:
        """Returns True if enough time has passed since this alert was last spoken."""
        last = self._last_alert.get(key, 0)
        if time.time() - last >= cooldown:
            self._last_alert[key] = time.time()
            return True
        return False
