"""
J.A.R.V.I.S. — Media & Spotify Control

Tier 1: Spotify Web API (spotipy) — search, play specific tracks, queue management
         Requires Spotify Premium for playback control
         .env: SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
         Free API keys: https://developer.spotify.com/dashboard (takes 2 min)

Tier 2: Windows media keys via pyautogui — always works, no setup needed
         (play/pause, next, previous, stop)

Requires: pip install spotipy  (optional — Tier 2 works without it)
"""

import os
import threading

_spotify_client = None
_spotify_lock   = threading.Lock()


def _get_spotify():
    """Lazy-init Spotify client. Returns None if not configured/installed."""
    global _spotify_client
    with _spotify_lock:
        if _spotify_client is not None:
            return _spotify_client

        client_id     = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
        client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
        if not client_id or not client_secret:
            return None

        try:
            import spotipy
            from spotipy.oauth2 import SpotifyOAuth

            scope = (
                "user-read-playback-state "
                "user-modify-playback-state "
                "user-read-currently-playing"
            )
            cache_path = os.path.join(os.path.expanduser("~"), ".jarvis_spotify_cache")

            _spotify_client = spotipy.Spotify(
                auth_manager=SpotifyOAuth(
                    client_id=client_id,
                    client_secret=client_secret,
                    redirect_uri="http://localhost:8080",
                    scope=scope,
                    open_browser=True,
                    cache_path=cache_path,
                )
            )
            return _spotify_client
        except ImportError:
            return None
        except Exception:
            return None


def _no_spotify_msg() -> str:
    return (
        "Spotify is not configured, sir. "
        "Add SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET to your .env file. "
        "Get free API keys at developer.spotify.com/dashboard. "
        "Using media keys for basic control."
    )


class MediaControl:

    @staticmethod
    def now_playing() -> str:
        """Get the currently playing track on Spotify."""
        sp = _get_spotify()
        if not sp:
            return _no_spotify_msg()
        try:
            current = sp.current_playback()
            if not current or not current.get("is_playing"):
                return "Nothing is currently playing on Spotify, sir."
            item    = current.get("item")
            if not item:
                return "Something is playing but track info is unavailable, sir."
            track   = item["name"]
            artist  = ", ".join(a["name"] for a in item["artists"])
            album   = item.get("album", {}).get("name", "")
            device  = current.get("device", {}).get("name", "unknown")
            vol     = current.get("device", {}).get("volume_percent", "?")
            album_s = f" from '{album}'" if album else ""
            return (
                f"Currently playing '{track}' by {artist}{album_s} "
                f"on {device} — volume {vol}%, sir."
            )
        except Exception as e:
            return f"Could not fetch Spotify status: {e}"

    @staticmethod
    def spotify_play(query: str = "") -> str:
        """Search Spotify for a track/artist/playlist and play it."""
        sp = _get_spotify()
        if not sp:
            import pyautogui
            pyautogui.press("playpause")
            return "Spotify not configured — toggled media play/pause instead, sir."

        if not query.strip():
            try:
                sp.start_playback()
                return "Playback resumed on Spotify, sir."
            except Exception as e:
                return f"Could not resume: {e}. Make sure Spotify is open and active, sir."

        try:
            results = sp.search(q=query, limit=3, type="track,artist,playlist")

            # Prefer track
            tracks = results.get("tracks", {}).get("items", [])
            if tracks:
                track  = tracks[0]
                name   = track["name"]
                artist = ", ".join(a["name"] for a in track["artists"])
                sp.start_playback(uris=[track["uri"]])
                return f"Playing '{name}' by {artist} on Spotify, sir."

            # Try artist
            artists = results.get("artists", {}).get("items", [])
            if artists:
                artist = artists[0]
                sp.start_playback(context_uri=artist["uri"])
                return f"Playing {artist['name']}'s music on Spotify, sir."

            # Try playlist
            playlists = results.get("playlists", {}).get("items", [])
            if playlists:
                pl = playlists[0]
                sp.start_playback(context_uri=pl["uri"])
                return f"Playing playlist '{pl['name']}' on Spotify, sir."

            return f"Could not find '{query}' on Spotify, sir."
        except Exception as e:
            return (
                f"Spotify playback error: {e}\n"
                "Make sure Spotify is open and you have a Premium subscription, sir."
            )

    @staticmethod
    def spotify_pause() -> str:
        sp = _get_spotify()
        if sp:
            try:
                sp.pause_playback()
                return "Spotify paused, sir."
            except Exception:
                pass
        import pyautogui
        pyautogui.press("playpause")
        return "Playback paused, sir."

    @staticmethod
    def spotify_next() -> str:
        sp = _get_spotify()
        if sp:
            try:
                sp.next_track()
                return "Skipped to next track, sir."
            except Exception:
                pass
        import pyautogui
        pyautogui.press("nexttrack")
        return "Skipped to next track, sir."

    @staticmethod
    def spotify_previous() -> str:
        sp = _get_spotify()
        if sp:
            try:
                sp.previous_track()
                return "Went back to previous track, sir."
            except Exception:
                pass
        import pyautogui
        pyautogui.press("prevtrack")
        return "Previous track, sir."

    @staticmethod
    def spotify_volume(level: int) -> str:
        """Set Spotify playback volume (0–100)."""
        level = max(0, min(100, level))
        sp = _get_spotify()
        if sp:
            try:
                sp.volume(level)
                return f"Spotify volume set to {level}%, sir."
            except Exception:
                pass
        return (
            "Could not set Spotify volume directly, sir. "
            "Use 'set system volume' to adjust system audio instead."
        )

    @staticmethod
    def spotify_queue(query: str) -> str:
        """Add a track to the Spotify playback queue."""
        sp = _get_spotify()
        if not sp:
            return _no_spotify_msg()
        try:
            results = sp.search(q=query, limit=1, type="track")
            tracks  = results.get("tracks", {}).get("items", [])
            if not tracks:
                return f"Could not find '{query}' on Spotify, sir."
            track  = tracks[0]
            name   = track["name"]
            artist = track["artists"][0]["name"]
            sp.add_to_queue(track["uri"])
            return f"Added '{name}' by {artist} to the Spotify queue, sir."
        except Exception as e:
            return f"Queue error: {e}"
