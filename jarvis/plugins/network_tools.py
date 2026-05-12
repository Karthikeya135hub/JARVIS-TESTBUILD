"""
J.A.R.V.I.S. — Network Tools
Diagnostics: ping, public/local IP, port check, DNS lookup, speed test.

  Ping       : subprocess → Windows ping
  IP info    : ipapi.co (free) → ipify.org fallback
  Port check : Python socket
  DNS lookup : Python socket
  Speed test : speedtest-cli package → Cloudflare CDN fallback

Usage:
  "Ping google.com"
  "What's my IP address?"
  "Check if port 443 is open on github.com"
  "DNS lookup for openai.com"
  "Test my internet speed"
"""

import socket
import subprocess
import time

import requests

_TIMEOUT = 8


class NetworkTools:

    @staticmethod
    def ping(host: str, count: int = 4) -> str:
        """Ping a hostname or IP and return latency stats."""
        host = host.strip().replace("https://", "").replace("http://", "").split("/")[0]
        try:
            result = subprocess.run(
                ["ping", "-n", str(count), host],
                capture_output=True, text=True, timeout=20,
            )
            out = result.stdout.lower()
            if "could not find host" in out or "unreachable" in out or "timed out" in out:
                return f"Host '{host}' could not be reached, sir."

            # Extract the statistics line
            lines = result.stdout.strip().splitlines()
            stats = [l.strip() for l in lines if "minimum" in l.lower() or "average" in l.lower()]
            if stats:
                return f"Ping to {host}:\n{stats[0]}"
            # Fallback: last non-empty line
            last = next((l.strip() for l in reversed(lines) if l.strip()), "")
            return f"Ping to {host}: {last}" if last else result.stdout.strip()[-200:]
        except subprocess.TimeoutExpired:
            return f"Ping to '{host}' timed out, sir."
        except Exception as e:
            return f"Ping failed: {e}"

    @staticmethod
    def get_ip_info() -> str:
        """Return local IP, public IP, location, and ISP."""
        lines = []

        # ── Local IP ─────────────────────────────────────────────────────────
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            lines.append(f"Local IP   : {local_ip}")
        except Exception:
            lines.append("Local IP   : unavailable")

        try:
            lines.append(f"Hostname   : {socket.gethostname()}")
        except Exception:
            pass

        # ── Public IP + geo via ipapi.co ──────────────────────────────────────
        try:
            r    = requests.get("https://ipapi.co/json/", timeout=6)
            data = r.json()
            lines.append(f"Public IP  : {data.get('ip', 'unknown')}")
            city    = data.get("city", "")
            country = data.get("country_name", "")
            isp     = data.get("org", "")
            if city or country:
                lines.append(f"Location   : {city}, {country}")
            if isp:
                lines.append(f"ISP        : {isp}")
        except Exception:
            # Fallback: just public IP
            try:
                r = requests.get("https://api.ipify.org?format=json", timeout=5)
                lines.append(f"Public IP  : {r.json().get('ip', 'unknown')}")
            except Exception:
                lines.append("Public IP  : unavailable")

        return "\n".join(lines) if lines else "Could not retrieve IP information, sir."

    @staticmethod
    def check_port(host: str, port: int) -> str:
        """Check if a TCP port is open on a host."""
        host = host.strip().replace("https://", "").replace("http://", "").split("/")[0]
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(5)
            code = s.connect_ex((host, port))
            s.close()
            if code == 0:
                return f"Port {port} on {host} is OPEN, sir."
            return f"Port {port} on {host} is CLOSED or filtered, sir."
        except socket.gaierror:
            return f"Host '{host}' could not be resolved, sir."
        except Exception as e:
            return f"Port check failed: {e}"

    @staticmethod
    def dns_lookup(domain: str) -> str:
        """Resolve a domain to its IP addresses."""
        domain = domain.strip().replace("https://", "").replace("http://", "").split("/")[0]
        try:
            hostname, aliases, ips = socket.gethostbyname_ex(domain)
            lines = [f"DNS lookup for {domain}:"]
            lines.append(f"  Resolved to : {hostname}")
            lines.append(f"  IP address(es): {', '.join(ips)}")
            if aliases:
                lines.append(f"  Aliases: {', '.join(aliases)}")
            return "\n".join(lines)
        except socket.gaierror as e:
            return f"DNS lookup failed for '{domain}': {e}"
        except Exception as e:
            return f"DNS error: {e}"

    @staticmethod
    def speed_test() -> str:
        """Run an internet speed test. Uses speedtest-cli if available."""
        # ── Method 1: speedtest-cli ───────────────────────────────────────────
        try:
            import speedtest as st
            s = st.Speedtest(secure=True)
            s.get_best_server()
            download = s.download() / 1_000_000   # bps → Mbps
            upload   = s.upload()   / 1_000_000
            ping     = s.results.ping
            server   = s.results.server
            srv_name = server.get("sponsor", "") or server.get("name", "")
            return (
                f"Speed test results, sir:\n"
                f"  Download : {download:.1f} Mbps\n"
                f"  Upload   : {upload:.1f} Mbps\n"
                f"  Ping     : {ping:.0f} ms\n"
                f"  Server   : {srv_name}"
            )
        except ImportError:
            pass
        except Exception as e:
            return f"Speed test error: {e}"

        # ── Method 2: Cloudflare 10 MB download timing ────────────────────────
        try:
            url   = "https://speed.cloudflare.com/__down?bytes=10000000"
            start = time.time()
            r     = requests.get(url, stream=True, timeout=30)
            total = 0
            for chunk in r.iter_content(chunk_size=65536):
                total += len(chunk)
            elapsed = time.time() - start
            mbps    = (total * 8 / elapsed) / 1_000_000
            return (
                f"Download speed estimate: {mbps:.1f} Mbps "
                f"({total // 1024 // 1024} MB in {elapsed:.1f}s), sir.\n"
                "For full up/download + ping, run: pip install speedtest-cli"
            )
        except Exception as e:
            return f"Speed test failed: {e}"
