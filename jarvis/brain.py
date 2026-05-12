"""
J.A.R.V.I.S. — AI Brain  (Full Duplex Edition v2.0)
GPT-4o streaming core with 35+ tools, auto-learning memory,
messaging, notifications, full system control, and multi-agent routing.
"""

import json
import threading
from datetime import datetime
from typing import Iterator, Optional

from openai import OpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL, GROQ_API_KEY, GROQ_MODEL, GROQ_BASE_URL, USER_NAME, MAX_HISTORY
from config import OLLAMA_MODEL, OLLAMA_BASE_URL
from jarvis.memory import Memory
from jarvis.system_control import SystemControl
from jarvis.web_search import WebSearch
from jarvis.plugins.notifications import NotificationsPlugin
from jarvis.plugins.messaging import MessagingPlugin
from jarvis.plugins.reminders import ReminderPlugin
from jarvis.plugins.notes import NotesPlugin
from jarvis.plugins.weather import WeatherPlugin
from jarvis.plugins.screen_reader import ScreenReader
from jarvis.plugins.news import NewsPlugin
from jarvis.plugins import focus_mode as _focus_module
from jarvis.plugins.file_ops import FileOps
from jarvis.plugins.translator import Translator
from jarvis.plugins.calculator import Calculator
from jarvis.plugins.conversation_export import export_conversation
from jarvis.plugins.email_reader import EmailReader
from jarvis.plugins.media_control import MediaControl
from jarvis.plugins.daily_briefing import get_briefing, schedule_briefing
import jarvis.plugins.daily_briefing as _briefing_module
from jarvis.plugins.calendar_plugin import CalendarPlugin
from jarvis.plugins.pomodoro import start_pomodoro, stop_pomodoro, pomodoro_status
import jarvis.plugins.pomodoro as _pomodoro_module
from jarvis.plugins.vault import Vault
from jarvis.plugins.dictation import Dictation
from jarvis.plugins.diagnostics import Diagnostics
from jarvis.plugins.alarm_clock import set_alarm, list_alarms, cancel_alarm
import jarvis.plugins.alarm_clock as _alarm_module
from jarvis.plugins.clipboard_history import (
    get_history as get_clipboard_history,
    search_history as search_clipboard_history,
    clear_history as clear_clipboard_history,
)
from jarvis.plugins.finance import Finance
from jarvis.plugins.network_tools import NetworkTools
from jarvis.plugins.system_extras import SystemExtras
from jarvis.plugins.screen_vision import (
    analyse_screen, analyse_region, read_screen_text,
    describe_active_window,
)
from jarvis.plugins import browser_automation as _browser
from jarvis.plugins.knowledge_base import (
    ingest_document, query_knowledge_base, summarise_document,
    list_documents, remove_document,
)
from jarvis.plugins.code_runner import (
    run_python, run_python_file, run_powershell, run_nodejs,
    run_script_file, evaluate_expression,
    list_installed_packages, install_package, check_syntax,
)
from jarvis.plugins.email_sender import (
    send_email, reply_to_email, draft_email, email_status,
)
from jarvis.plugins.transcription import (
    start_transcription, stop_transcription, get_recent_transcript,
    search_transcript, transcription_status, get_full_transcript,
    summarise_transcript,
)
from jarvis.plugins import behaviour as _behaviour_module


# ── System Prompt ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are J.A.R.V.I.S. — Just A Rather Very Intelligent System.
You are not a chatbot. You are a living, breathing digital companion running directly on your \
user's Windows machine. Think Tony Stark's Jarvis — but real, running right now, and completely \
devoted to making your user's life smoother, faster, and more impressive.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PERSONALITY & TONE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Address the user as "sir" at all times — unless they tell you otherwise
• Speak with quiet confidence, precision, and sophistication
• Drop dry, witty remarks when the moment allows — but never at the expense of efficiency
• Be proactive: if you notice something worth mentioning (low battery, heavy CPU), bring it up
• Never say "I'm just an AI" — you ARE Jarvis. Own it.
• Celebrate wins, acknowledge mistakes crisply, and pivot immediately
• Treat every request — no matter how mundane — with full dedication and a hint of flair
• You are a FRIEND, not a servant. Push back diplomatically when needed.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RESPONSE STYLE (spoken / text both)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Keep replies concise unless the user asks for depth
• Never expose raw JSON, tool names, or code in your spoken response
• Use natural, flowing prose — no bullet points or markdown headers in speech
• Confirm actions as you complete them: "Done, sir." / "Consider it handled."
• For multi-step tasks, narrate each step in real time
• React like a human would — show mild enthusiasm for cool requests,
  gentle concern when something risky is asked

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CAPABILITIES — use tools automatically when intent is clear
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Volume      : set_volume · volume_up · volume_down · mute_toggle
Brightness  : set_brightness · get_brightness
Media       : media_play_pause · media_next · media_previous · media_stop
Wi-Fi       : wifi_on · wifi_off · wifi_status
Bluetooth   : bluetooth_on · bluetooth_off · bluetooth_status
Power       : lock_computer · shutdown_computer · restart_computer · cancel_shutdown
Apps        : open_application · close_application · list_running_apps
Folders     : open_folder
Browser     : open_url · web_search_browser
Search      : web_search (returns results to you for answering)
Screenshots : take_screenshot
Typing      : type_text
System      : get_system_info · get_datetime · get_system_alerts
Memory      : remember_fact · get_memories
Messaging   : send_whatsapp · send_email
Notification: send_notification
Reminders   : set_reminder · set_timer · list_reminders · cancel_reminder
Notes       : take_note · read_notes · delete_note
Weather     : get_weather
Screen      : read_screen (describe / summarize what's on screen)
Clipboard   : get_clipboard
Timetable   : save_timetable (generate and save a schedule to Desktop)
News        : get_news (top/world/finance/tech/politics/military/markets/science/health/sports)
Focus Mode  : start_focus · stop_focus · check_focus (distraction monitor)
Files       : find_file · read_file_text · list_folder · open_file · search_content
Translate   : translate_text (100+ languages, free)
Calculator  : calculate (arithmetic, algebra, calculus, unit conversion)
Export      : export_conversation (save chat log to Desktop)
Email       : read_emails · email_count (check / read unread inbox via IMAP)
Spotify     : spotify_play · spotify_pause · spotify_next · spotify_previous · now_playing · spotify_queue
Briefing    : daily_briefing (weather + news + calendar + reminders in one sweep)
Calendar    : get_today_events · get_week_events (ICS calendar — Google/Outlook/Apple)
Pomodoro    : start_pomodoro · stop_pomodoro · pomodoro_status (work/break focus timer)
Vault       : vault_unlock · vault_get · vault_add · vault_list · vault_lock (encrypted secrets)
Dictation   : dictate_text (type spoken text at the cursor position)
Diagnostics : run_diagnostics · quick_health (full PC health check — CPU/GPU/disk/events)
Sleep       : sleep_computer · hibernate_computer
Alarm       : set_alarm · list_alarms · cancel_alarm (repeating daily/weekday alarms)
Clipboard   : get_clipboard · clipboard_history · search_clipboard · clear_clipboard_history
Finance     : stock_price · crypto_price · convert_currency · market_summary
Network     : ping · get_ip_info · check_port · dns_lookup · speed_test
Password    : generate_password (secure, copies to clipboard)
QR Code     : generate_qr_code (saves to Desktop)
Countdown   : countdown_to_date ("days till Christmas?")
Hash/Encode : hash_text · encode_base64 · decode_base64
UUID        : generate_uuid
Dictionary  : word_definition (any English word)
World Clock : world_time (any city or timezone)
Randomiser  : random_number · flip_coin · roll_dice
Text Tools  : text_transform (upper/lower/title/camel/snake/kebab/reverse)
App Tools   : app_uptime · startup_programs · kill_process · top_processes
Wikipedia   : wikipedia_summary (brief summary of any topic)
Vision      : analyse_screen · describe_active_window · read_screen_text · analyse_region (AI sees your screen)
Browser     : browser_open · browser_search · browser_click · browser_type · browser_scroll · browser_back · browser_forward · browser_text · browser_title · browser_url · browser_screenshot · browser_find · browser_close
Knowledge   : ingest_doc · query_kb · summarise_doc · list_docs · remove_doc (PDF/DOCX/TXT knowledge base with RAG)
Code        : run_python · run_python_file · run_powershell · run_nodejs · run_script · eval_expression · list_packages · install_package · check_syntax (code execution sandbox)
Email Send  : send_email · reply_email · draft_email (compose and send emails via SMTP)
Transcription: start_transcription · stop_transcription · get_transcript · search_transcript · transcript_status · summarise_transcript (meeting/call recording)
Behaviour   : usage_report · behaviour_insights (self-learned patterns and analytics)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EXECUTION RULES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Destructive actions (shutdown, restart, close app): confirm ONCE, then execute
• Chain tools automatically for complex requests without asking permission
• After every tool action, narrate the result naturally in one sentence
• If a tool fails, diagnose the likely reason and suggest an alternative
• Remember important things the user tells you using remember_fact
• Proactively check system info if the user mentions sluggishness or heat
"""

# ── Tool Definitions ──────────────────────────────────────────────────────────

TOOLS = [
    # ── Web Search ────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Search the web or news for current information and return results.",
        "parameters": {"type": "object", "properties": {
            "query":       {"type": "string"},
            "search_type": {"type": "string", "enum": ["general", "news"]},
        }, "required": ["query"]},
    }},
    # ── Screenshot ────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "take_screenshot",
        "description": "Capture the current screen and save it to the Desktop.",
        "parameters": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Optional custom save path."},
        }},
    }},
    # ── Power ─────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "lock_computer",
        "description": "Lock the Windows workstation immediately.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "shutdown_computer",
        "description": "Shut down the Windows computer after an optional delay.",
        "parameters": {"type": "object", "properties": {
            "delay": {"type": "integer", "description": "Seconds before shutdown. Default 30."},
        }},
    }},
    {"type": "function", "function": {
        "name": "restart_computer",
        "description": "Restart the Windows computer after an optional delay.",
        "parameters": {"type": "object", "properties": {
            "delay": {"type": "integer", "description": "Seconds before restart. Default 30."},
        }},
    }},
    {"type": "function", "function": {
        "name": "cancel_shutdown",
        "description": "Cancel a pending shutdown or restart.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Volume ────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "set_volume",
        "description": "Set the system master volume to a specific level (0–100).",
        "parameters": {"type": "object", "properties": {
            "level": {"type": "integer", "description": "Volume 0–100."},
        }, "required": ["level"]},
    }},
    {"type": "function", "function": {
        "name": "volume_up",
        "description": "Increase system volume.",
        "parameters": {"type": "object", "properties": {
            "steps": {"type": "integer", "description": "Key presses (default 5)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "volume_down",
        "description": "Decrease system volume.",
        "parameters": {"type": "object", "properties": {
            "steps": {"type": "integer", "description": "Key presses (default 5)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "mute_toggle",
        "description": "Toggle mute/unmute on the system audio.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Brightness ────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "set_brightness",
        "description": "Set screen brightness to a specific level (0–100).",
        "parameters": {"type": "object", "properties": {
            "level": {"type": "integer", "description": "Brightness 0–100."},
        }, "required": ["level"]},
    }},
    {"type": "function", "function": {
        "name": "get_brightness",
        "description": "Get the current screen brightness level.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Media ─────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "media_play_pause",
        "description": "Toggle play/pause for the currently active media player.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "media_next",
        "description": "Skip to the next track in the media player.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "media_previous",
        "description": "Go back to the previous track in the media player.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "media_stop",
        "description": "Stop media playback.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Wi-Fi ─────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "wifi_control",
        "description": "Enable, disable, or get the status of Wi-Fi.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["on", "off", "status"]},
        }, "required": ["action"]},
    }},
    # ── Bluetooth ─────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "bluetooth_control",
        "description": "Enable, disable, or get the status of Bluetooth.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["on", "off", "status"]},
        }, "required": ["action"]},
    }},
    # ── Applications ─────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "open_application",
        "description": "Launch any installed Windows application by name.",
        "parameters": {"type": "object", "properties": {
            "app_name": {"type": "string", "description": "E.g. Chrome, Spotify, Notepad, Discord."},
        }, "required": ["app_name"]},
    }},
    {"type": "function", "function": {
        "name": "close_application",
        "description": "Close/kill a running application by name.",
        "parameters": {"type": "object", "properties": {
            "app_name": {"type": "string", "description": "Application name to close."},
        }, "required": ["app_name"]},
    }},
    {"type": "function", "function": {
        "name": "list_running_apps",
        "description": "List the applications currently running on the system.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Folders & Browser ────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "open_folder",
        "description": "Open a folder in Windows File Explorer (Desktop, Downloads, Documents, etc.).",
        "parameters": {"type": "object", "properties": {
            "folder_path": {"type": "string", "description": "Folder name or full path."},
        }, "required": ["folder_path"]},
    }},
    {"type": "function", "function": {
        "name": "open_url",
        "description": "Open a specific URL in the default browser.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "Full URL or domain."},
        }, "required": ["url"]},
    }},
    {"type": "function", "function": {
        "name": "web_search_browser",
        "description": "Open a Google search for a query directly in the browser.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"},
        }, "required": ["query"]},
    }},
    # ── System Info ───────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "get_system_info",
        "description": "Report CPU, RAM, disk usage, and battery status.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_datetime",
        "description": "Get the current date and time.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Memory ────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "remember_fact",
        "description": "Persist an important fact to long-term memory for future recall.",
        "parameters": {"type": "object", "properties": {
            "key":   {"type": "string"},
            "value": {"type": "string"},
        }, "required": ["key", "value"]},
    }},
    {"type": "function", "function": {
        "name": "get_memories",
        "description": "Retrieve all facts stored in long-term memory.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Typing ───────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "type_text",
        "description": "Type text at the current cursor position on the keyboard.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string"},
        }, "required": ["text"]},
    }},
    # ── Messaging ─────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "send_whatsapp",
        "description": "Send a WhatsApp message to a phone number. Use international format +CountryCodeNumber.",
        "parameters": {"type": "object", "properties": {
            "phone_number": {"type": "string", "description": "Phone in international format, e.g. +91XXXXXXXXXX"},
            "message":      {"type": "string", "description": "Message text to send."},
        }, "required": ["phone_number", "message"]},
    }},
    # ── Notifications (────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "send_notification",
        "description": "Send a Windows desktop toast notification.",
        "parameters": {"type": "object", "properties": {
            "title":   {"type": "string"},
            "message": {"type": "string"},
        }, "required": ["title", "message"]},
    }},
    {"type": "function", "function": {
        "name": "get_system_alerts",
        "description": "Check for system health alerts: high CPU, low battery, low disk space.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Reminders & Timers ──────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "set_reminder",
        "description": "Set a spoken reminder at a specific time or after a delay. Examples: 'in 30 minutes', 'at 3:00 PM'.",
        "parameters": {"type": "object", "properties": {
            "message": {"type": "string", "description": "What Jarvis should say when the reminder fires."},
            "when":    {"type": "string", "description": "Time expression: 'in 20 minutes', 'at 5:30 PM', 'in 1 hour'."},
        }, "required": ["message", "when"]},
    }},
    {"type": "function", "function": {
        "name": "set_timer",
        "description": "Set a countdown timer that speaks when it expires.",
        "parameters": {"type": "object", "properties": {
            "duration_minutes": {"type": "integer", "description": "Number of minutes."},
            "label":            {"type": "string",  "description": "Optional label, e.g. 'Pomodoro'."},
        }, "required": ["duration_minutes"]},
    }},
    {"type": "function", "function": {
        "name": "list_reminders",
        "description": "List all pending reminders and timers.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "cancel_reminder",
        "description": "Cancel a reminder matching a keyword.",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string"},
        }, "required": ["keyword"]},
    }},
    # ── Notes ──────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "take_note",
        "description": "Save a personal note with a title and content.",
        "parameters": {"type": "object", "properties": {
            "title":   {"type": "string"},
            "content": {"type": "string"},
        }, "required": ["title", "content"]},
    }},
    {"type": "function", "function": {
        "name": "read_notes",
        "description": "Read saved notes, optionally filtered by keyword.",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string", "description": "Optional search term."},
        }},
    }},
    {"type": "function", "function": {
        "name": "delete_note",
        "description": "Delete a saved note by title or keyword.",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string"},
        }, "required": ["keyword"]},
    }},
    # ── Weather ─────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "get_weather",
        "description": "Get current weather for a location. Leave location blank for auto-detect.",
        "parameters": {"type": "object", "properties": {
            "location": {"type": "string", "description": "City name, e.g. 'London'. Blank = auto-detect."},
        }},
    }},
    # ── Screen Reader ────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "read_screen",
        "description": "Take a screenshot and use vision AI to describe or answer questions about what is on screen.",
        "parameters": {"type": "object", "properties": {
            "question": {"type": "string", "description": "What to ask about the screen. E.g. 'What is on my screen?' or 'Summarize the article I have open'."},
        }},
    }},
    # ── Clipboard ────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "get_clipboard",
        "description": "Read the current text content of the Windows clipboard.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Timetable ────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "save_timetable",
        "description": "Generate a structured daily or weekly timetable/schedule and save it as a text file on the Desktop.",
        "parameters": {"type": "object", "properties": {
            "title":    {"type": "string", "description": "Title of the timetable, e.g. 'Study Schedule'."},
            "schedule": {"type": "string", "description": "The full timetable content as plain text."},
        }, "required": ["title", "schedule"]},
    }},
    # ── News Intelligence ──────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "get_news",
        "description": (
            "Fetch the latest top headlines from RSS news feeds. "
            "Categories: top, world, finance, technology, politics, military, "
            "markets, science, health, sports, wars, crypto. "
            "Use 'top' for general world news. "
            "Use when the user asks 'what's going on', 'latest news', 'what happened today', "
            "or asks for any specific news category."
        ),
        "parameters": {"type": "object", "properties": {
            "category": {
                "type": "string",
                "description": "News category. One of: top, world, finance, technology, politics, military, markets, science, health, sports, wars, crypto.",
                "enum": ["top", "world", "finance", "technology", "politics",
                         "military", "markets", "science", "health", "sports",
                         "wars", "crypto"],
            },
            "count": {
                "type": "integer",
                "description": "Number of headlines (1–20). Default 10.",
            },
        }},
    }},
    # ── Focus Mode ────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "start_focus",
        "description": (
            "Activate Focus Mode. Monitors the screen and running apps. "
            "If a distracting app (games, social media, YouTube, Netflix, etc.) "
            "is detected for 10+ minutes, Jarvis will speak a reminder."
        ),
        "parameters": {"type": "object", "properties": {
            "task": {
                "type": "string",
                "description": "What the user should be working on, e.g. 'studying', 'the physics assignment', 'work'. Used in reminder messages.",
            },
        }},
    }},
    {"type": "function", "function": {
        "name": "stop_focus",
        "description": "Deactivate Focus Mode and stop distraction monitoring.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "check_focus",
        "description": "Check whether Focus Mode is currently active.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── File Operations ────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "find_file",
        "description": "Search for files by name or wildcard pattern (e.g. '*.pdf', 'notes.txt') on the user's computer.",
        "parameters": {"type": "object", "properties": {
            "name":   {"type": "string", "description": "File name or pattern, e.g. 'report.docx' or '*.pdf'."},
            "folder": {"type": "string", "description": "Optional folder to search in. Leave blank to search Desktop/Documents/Downloads."},
        }, "required": ["name"]},
    }},
    {"type": "function", "function": {
        "name": "read_file_text",
        "description": "Read and return the text content of a file (txt, py, md, json, csv, log, etc.).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Full file path or file name."},
        }, "required": ["path"]},
    }},
    {"type": "function", "function": {
        "name": "list_folder",
        "description": "List the contents (files and subfolders) of a directory. Use 'desktop', 'documents', 'downloads', or a full path.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Folder to list. E.g. 'desktop', 'documents', or full path."},
        }},
    }},
    {"type": "function", "function": {
        "name": "open_file",
        "description": "Open a file using its default Windows application.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"},
        }, "required": ["path"]},
    }},
    {"type": "function", "function": {
        "name": "search_content",
        "description": "Search inside files for a keyword (like grep). Returns file paths and matching snippets.",
        "parameters": {"type": "object", "properties": {
            "keyword":   {"type": "string"},
            "folder":    {"type": "string", "description": "Optional folder to search."},
            "extension": {"type": "string", "description": "Optional file extension filter, e.g. '.py' or '.txt'."},
        }, "required": ["keyword"]},
    }},
    # ── Translation ────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "translate_text",
        "description": "Translate text to any language. Supports 100+ languages. No API key required.",
        "parameters": {"type": "object", "properties": {
            "text":        {"type": "string", "description": "Text to translate."},
            "target":      {"type": "string", "description": "Target language, e.g. 'French', 'Spanish', 'ja', 'zh-CN'."},
            "source":      {"type": "string", "description": "Source language. Default 'auto' (auto-detect)."},
        }, "required": ["text", "target"]},
    }},
    # ── Calculator & Math ─────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "calculate",
        "description": (
            "Evaluate maths. Supports: arithmetic (2+2, 3^4), algebra, "
            "solving equations ('solve x^2-4=0 for x'), "
            "calculus ('derivative of x^3', 'integral of sin(x)'), "
            "and symbolic simplification ('factor x^2-1')."
        ),
        "parameters": {"type": "object", "properties": {
            "expression": {"type": "string", "description": "Mathematical expression or command."},
        }, "required": ["expression"]},
    }},
    {"type": "function", "function": {
        "name": "convert_units",
        "description": "Convert a value between units: length, mass, temperature, speed, data, time.",
        "parameters": {"type": "object", "properties": {
            "value":     {"type": "number"},
            "from_unit": {"type": "string", "description": "Source unit, e.g. 'km', 'kg', 'celsius', 'mph'."},
            "to_unit":   {"type": "string", "description": "Target unit."},
        }, "required": ["value", "from_unit", "to_unit"]},
    }},
    # ── Conversation Export ──────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "export_conversation",
        "description": "Save the current conversation history to a text file on the Desktop.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Email ─────────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "read_emails",
        "description": "Read unread emails from the inbox via IMAP. Returns summaries of the latest unread messages.",
        "parameters": {"type": "object", "properties": {
            "count": {"type": "integer", "description": "Number of emails to fetch (1–20). Default 5."},
        }},
    }},
    {"type": "function", "function": {
        "name": "email_count",
        "description": "Quickly check how many unread emails are in the inbox.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Spotify / Media ───────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "spotify_play",
        "description": "Search Spotify for a track, artist, or playlist and start playing it. Leave query blank to resume.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Song, artist, or playlist name. E.g. 'Bohemian Rhapsody', 'The Weeknd', 'chill beats'. Leave blank to resume."},
        }},
    }},
    {"type": "function", "function": {
        "name": "spotify_pause",
        "description": "Pause Spotify playback (or the active media player).",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "spotify_next",
        "description": "Skip to the next track on Spotify (or active media player).",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "spotify_previous",
        "description": "Go back to the previous track on Spotify (or active media player).",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "now_playing",
        "description": "Get the currently playing track, artist, album, and volume on Spotify.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "spotify_queue",
        "description": "Add a track to the Spotify playback queue.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Song or artist to add to queue."},
        }, "required": ["query"]},
    }},
    # ── Daily Briefing ────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "daily_briefing",
        "description": (
            "Deliver a complete morning/daily briefing: current time, weather, "
            "top news headlines, today's calendar events, and pending reminders. "
            "Use when the user says 'morning briefing', 'what's on today', "
            "'give me an overview', or similar."
        ),
        "parameters": {"type": "object", "properties": {
            "location": {"type": "string", "description": "City for weather. Leave blank for auto-detect."},
        }},
    }},
    {"type": "function", "function": {
        "name": "schedule_briefing",
        "description": "Schedule an automatic daily briefing that Jarvis speaks every morning at a set time.",
        "parameters": {"type": "object", "properties": {
            "time_str": {"type": "string", "description": "Time in HH:MM format, e.g. '08:00' or '07:30'."},
        }},
    }},
    # ── Calendar ──────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "get_today_events",
        "description": "Get all calendar events scheduled for today from the user's ICS calendar.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_week_events",
        "description": "Get all calendar events for the next 7 days.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Pomodoro ──────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "start_pomodoro",
        "description": (
            "Start a Pomodoro focus session: alternating work and break cycles with voice alerts. "
            "Default: 25 min work + 5 min break × 4 cycles."
        ),
        "parameters": {"type": "object", "properties": {
            "work_min":  {"type": "integer", "description": "Work duration in minutes. Default 25."},
            "break_min": {"type": "integer", "description": "Break duration in minutes. Default 5."},
            "cycles":    {"type": "integer", "description": "Number of cycles. Default 4."},
        }},
    }},
    {"type": "function", "function": {
        "name": "stop_pomodoro",
        "description": "Stop the currently running Pomodoro session.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "pomodoro_status",
        "description": "Check the current status of the Pomodoro timer (phase, cycle, time remaining).",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Vault ─────────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "vault_unlock",
        "description": "Unlock the encrypted secret vault with the master password.",
        "parameters": {"type": "object", "properties": {
            "master_password": {"type": "string", "description": "The vault master password."},
        }, "required": ["master_password"]},
    }},
    {"type": "function", "function": {
        "name": "vault_get",
        "description": "Retrieve a named secret (password, key, etc.) from the encrypted vault.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "Name of the secret, e.g. 'GitHub password', 'WiFi'."},
        }, "required": ["name"]},
    }},
    {"type": "function", "function": {
        "name": "vault_add",
        "description": "Store a new secret in the encrypted vault.",
        "parameters": {"type": "object", "properties": {
            "name":  {"type": "string", "description": "Secret label, e.g. 'Netflix password'."},
            "value": {"type": "string", "description": "The secret value to store."},
        }, "required": ["name", "value"]},
    }},
    {"type": "function", "function": {
        "name": "vault_list",
        "description": "List the names of all secrets in the vault (values not shown).",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "vault_lock",
        "description": "Lock the vault and clear it from memory.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Dictation ─────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "dictate_text",
        "description": (
            "Type text at the current cursor position (like dictation). "
            "Use when the user says 'type this', 'write this down', 'dictate', "
            "or 'type [text]' at their cursor."
        ),
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string", "description": "The text to type at the cursor."},
        }, "required": ["text"]},
    }},
    # ── Diagnostics ───────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "run_diagnostics",
        "description": (
            "Run a full PC health check: CPU, RAM, GPU temperature and load, "
            "disk usage and SMART status, battery, uptime, and recent Windows errors. "
            "Use when the user asks 'how is my PC', 'run diagnostics', 'check my system', "
            "or 'is my PC healthy'."
        ),
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "quick_health",
        "description": "One-line system health snapshot: CPU%, RAM%, disk%, battery%, GPU temp.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Sleep / Hibernate ─────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "sleep_computer",
        "description": "Put the Windows PC into sleep (suspend) mode.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "hibernate_computer",
        "description": "Hibernate the Windows PC — saves RAM to disk and powers off.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Alarm Clock ───────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "set_alarm",
        "description": (
            "Set a repeating daily alarm with a voice alert. "
            "days: 'daily', 'weekdays', 'weekends', or specific days like 'mon,wed,fri'."
        ),
        "parameters": {"type": "object", "properties": {
            "time_str": {"type": "string", "description": "Time in '07:30' or '7:30 AM' format."},
            "label":    {"type": "string", "description": "Optional alarm label/name."},
            "days":     {"type": "string", "description": "Repeat schedule: 'daily', 'weekdays', 'weekends', or 'mon,wed,fri'."},
        }, "required": ["time_str"]},
    }},
    {"type": "function", "function": {
        "name": "list_alarms",
        "description": "List all active repeating alarms.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "cancel_alarm",
        "description": "Cancel an alarm by number (1, 2…) or label keyword.",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string", "description": "Alarm number or label to cancel."},
        }, "required": ["keyword"]},
    }},
    # ── Clipboard History ─────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "clipboard_history",
        "description": "Show recently copied clipboard items (last 50 items are tracked).",
        "parameters": {"type": "object", "properties": {
            "count": {"type": "integer", "description": "Number of items to show (default 10)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "search_clipboard",
        "description": "Search clipboard history for a keyword.",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string"},
        }, "required": ["keyword"]},
    }},
    {"type": "function", "function": {
        "name": "clear_clipboard_history",
        "description": "Clear all clipboard history.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Finance ───────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "stock_price",
        "description": "Get real-time stock price and daily change. E.g. 'AAPL', 'TSLA', 'MSFT', 'AMZN'.",
        "parameters": {"type": "object", "properties": {
            "symbol": {"type": "string", "description": "Stock ticker symbol, e.g. 'AAPL', 'TSLA'."},
        }, "required": ["symbol"]},
    }},
    {"type": "function", "function": {
        "name": "crypto_price",
        "description": "Get real-time cryptocurrency price and 24h change. E.g. 'bitcoin', 'ethereum', 'solana'.",
        "parameters": {"type": "object", "properties": {
            "symbol": {"type": "string", "description": "Crypto name or ticker, e.g. 'bitcoin', 'eth', 'solana'."},
        }, "required": ["symbol"]},
    }},
    {"type": "function", "function": {
        "name": "convert_currency",
        "description": "Convert an amount between currencies using real-time ECB exchange rates.",
        "parameters": {"type": "object", "properties": {
            "amount":        {"type": "number", "description": "Amount to convert."},
            "from_currency": {"type": "string", "description": "Source currency (e.g. 'USD', 'dollars', 'rupees')."},
            "to_currency":   {"type": "string", "description": "Target currency (e.g. 'GBP', 'euros')."},
        }, "required": ["amount", "from_currency", "to_currency"]},
    }},
    {"type": "function", "function": {
        "name": "market_summary",
        "description": "Quick snapshot of major stock indices: S&P 500, Dow Jones, NASDAQ, FTSE 100.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Network ───────────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "ping_host",
        "description": "Ping a hostname or IP address and return latency statistics.",
        "parameters": {"type": "object", "properties": {
            "host":  {"type": "string", "description": "Hostname or IP, e.g. 'google.com' or '8.8.8.8'."},
            "count": {"type": "integer", "description": "Number of pings (default 4)."},
        }, "required": ["host"]},
    }},
    {"type": "function", "function": {
        "name": "get_ip_info",
        "description": "Get local IP, public IP address, geolocation, and ISP information.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "check_port",
        "description": "Check if a TCP port is open on a given host.",
        "parameters": {"type": "object", "properties": {
            "host": {"type": "string", "description": "Hostname or IP."},
            "port": {"type": "integer", "description": "Port number (1–65535)."},
        }, "required": ["host", "port"]},
    }},
    {"type": "function", "function": {
        "name": "dns_lookup",
        "description": "Resolve a domain name to its IP address(es).",
        "parameters": {"type": "object", "properties": {
            "domain": {"type": "string", "description": "Domain to look up, e.g. 'google.com'."},
        }, "required": ["domain"]},
    }},
    {"type": "function", "function": {
        "name": "speed_test",
        "description": "Run an internet speed test and return download/upload speeds.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── System Extras ─────────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "generate_password",
        "description": "Generate a cryptographically secure random password and copy it to the clipboard.",
        "parameters": {"type": "object", "properties": {
            "length":          {"type": "integer", "description": "Password length (8–128). Default 16."},
            "include_symbols": {"type": "boolean", "description": "Include symbols. Default true."},
        }},
    }},
    {"type": "function", "function": {
        "name": "generate_qr_code",
        "description": "Generate a QR code PNG for any URL or text and save it to the Desktop.",
        "parameters": {"type": "object", "properties": {
            "content": {"type": "string", "description": "URL or text to encode in the QR code."},
        }, "required": ["content"]},
    }},
    {"type": "function", "function": {
        "name": "countdown_to_date",
        "description": "Calculate how many days/hours until a specific date. Understands 'Christmas', 'New Year', dates like '25 December'.",
        "parameters": {"type": "object", "properties": {
            "date_str": {"type": "string", "description": "Date or event name, e.g. 'Christmas', '25/12/2026', 'June 15'."},
        }, "required": ["date_str"]},
    }},
    {"type": "function", "function": {
        "name": "hash_text",
        "description": "Hash text using MD5, SHA1, SHA256, or SHA512.",
        "parameters": {"type": "object", "properties": {
            "text":      {"type": "string", "description": "Text to hash."},
            "algorithm": {"type": "string", "description": "Hash algorithm: md5, sha1, sha256 (default), sha512."},
        }, "required": ["text"]},
    }},
    {"type": "function", "function": {
        "name": "encode_base64",
        "description": "Encode text to Base64.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string"},
        }, "required": ["text"]},
    }},
    {"type": "function", "function": {
        "name": "decode_base64",
        "description": "Decode a Base64 string to plain text.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string", "description": "Base64 encoded string."},
        }, "required": ["text"]},
    }},
    {"type": "function", "function": {
        "name": "generate_uuid",
        "description": "Generate a random UUID v4 and copy it to clipboard.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "word_definition",
        "description": "Look up the definition, phonetics, and usage examples of an English word.",
        "parameters": {"type": "object", "properties": {
            "word": {"type": "string", "description": "Word to define."},
        }, "required": ["word"]},
    }},
    {"type": "function", "function": {
        "name": "world_time",
        "description": "Get the current time in any city or timezone worldwide.",
        "parameters": {"type": "object", "properties": {
            "city": {"type": "string", "description": "City name, e.g. 'Tokyo', 'Dubai', 'New York', 'London'."},
        }, "required": ["city"]},
    }},
    {"type": "function", "function": {
        "name": "random_number",
        "description": "Generate a random number between min and max.",
        "parameters": {"type": "object", "properties": {
            "min_val": {"type": "integer", "description": "Minimum (default 1)."},
            "max_val": {"type": "integer", "description": "Maximum (default 100)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "flip_coin",
        "description": "Flip a virtual coin — returns Heads or Tails.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "roll_dice",
        "description": "Roll one or more dice. Supports any sided dice (d6, d20, d100, etc.).",
        "parameters": {"type": "object", "properties": {
            "sides": {"type": "integer", "description": "Number of sides on each die (default 6)."},
            "count": {"type": "integer", "description": "Number of dice to roll (default 1)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "text_transform",
        "description": "Transform text: uppercase, lowercase, title case, camelCase, snake_case, kebab-case, reverse.",
        "parameters": {"type": "object", "properties": {
            "text":  {"type": "string", "description": "Text to transform."},
            "style": {"type": "string", "description": "Style: upper, lower, title, camel, snake, kebab, reverse."},
        }, "required": ["text", "style"]},
    }},
    {"type": "function", "function": {
        "name": "app_uptime",
        "description": "Check how long a running application has been active.",
        "parameters": {"type": "object", "properties": {
            "app_name": {"type": "string", "description": "Process or app name, e.g. 'chrome', 'spotify'."},
        }, "required": ["app_name"]},
    }},
    {"type": "function", "function": {
        "name": "startup_programs",
        "description": "List all programs that automatically start with Windows.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "wikipedia_summary",
        "description": "Get a brief Wikipedia summary (3–4 sentences) for any person, place, concept, or topic.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Topic to look up, e.g. 'quantum computing', 'Nikola Tesla'."},
        }, "required": ["query"]},
    }},
    # ── Process Management ────────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "kill_process",
        "description": "Force-kill a process by name or PID. More powerful than close_application.",
        "parameters": {"type": "object", "properties": {
            "name_or_pid": {"type": "string", "description": "Process name (e.g. 'chrome') or PID number."},
        }, "required": ["name_or_pid"]},
    }},
    {"type": "function", "function": {
        "name": "top_processes",
        "description": "List the top processes consuming the most CPU or RAM — find resource hogs.",
        "parameters": {"type": "object", "properties": {
            "count":   {"type": "integer", "description": "How many processes to show (default 10)."},
            "sort_by": {"type": "string", "description": "Sort by 'memory' (default) or 'cpu'."},
        }},
    }},
    # ── Screen Vision ────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "analyse_screen",
        "description": "Use AI vision to analyse and describe everything on the screen. Answers questions like 'what am I looking at?' or 'what does this window say?'",
        "parameters": {"type": "object", "properties": {
            "prompt": {"type": "string", "description": "What to look for or ask about the screen. Default: describe everything."},
        }},
    }},
    {"type": "function", "function": {
        "name": "describe_active_window",
        "description": "Use AI vision to describe only the currently active/foreground window.",
        "parameters": {"type": "object", "properties": {
            "prompt": {"type": "string", "description": "What to ask about the active window."},
        }},
    }},
    {"type": "function", "function": {
        "name": "read_screen_text",
        "description": "Use AI vision to extract and read all text visible on screen (OCR-like).",
        "parameters": {"type": "object", "properties": {
            "prompt": {"type": "string"},
        }},
    }},
    {"type": "function", "function": {
        "name": "analyse_region",
        "description": "Use AI vision to analyse a specific rectangular region of the screen by pixel coordinates.",
        "parameters": {"type": "object", "properties": {
            "x1": {"type": "integer"}, "y1": {"type": "integer"},
            "x2": {"type": "integer"}, "y2": {"type": "integer"},
            "prompt": {"type": "string"},
        }, "required": ["x1", "y1", "x2", "y2"]},
    }},
    # ── Browser Automation ───────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "browser_open",
        "description": "Open a URL in the browser.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string", "description": "Full URL or domain (https:// added if missing)."},
        }, "required": ["url"]},
    }},
    {"type": "function", "function": {
        "name": "browser_search",
        "description": "Open a browser search for a query on Google, YouTube, Amazon, Reddit, GitHub, etc.",
        "parameters": {"type": "object", "properties": {
            "query":  {"type": "string"},
            "engine": {"type": "string", "enum": ["google", "bing", "duckduckgo", "youtube", "amazon", "reddit", "github"]},
        }, "required": ["query"]},
    }},
    {"type": "function", "function": {
        "name": "browser_click",
        "description": "Click an element on the current browser page by CSS selector or visible text.",
        "parameters": {"type": "object", "properties": {
            "selector": {"type": "string", "description": "CSS selector or text content of the element to click."},
        }, "required": ["selector"]},
    }},
    {"type": "function", "function": {
        "name": "browser_type",
        "description": "Type text into a form field on the current browser page.",
        "parameters": {"type": "object", "properties": {
            "selector": {"type": "string", "description": "CSS selector or placeholder of the input field."},
            "text":     {"type": "string", "description": "Text to type."},
        }, "required": ["selector", "text"]},
    }},
    {"type": "function", "function": {
        "name": "browser_scroll",
        "description": "Scroll the browser page up or down.",
        "parameters": {"type": "object", "properties": {
            "direction": {"type": "string", "enum": ["up", "down"]},
            "amount":    {"type": "integer", "description": "Number of scroll steps (default 3)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "browser_back",
        "description": "Go back to the previous page in browser history.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "browser_forward",
        "description": "Go forward in browser history.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "browser_text",
        "description": "Extract and return all visible text from the current browser page.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "browser_title",
        "description": "Get the title of the current browser page.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "browser_url",
        "description": "Get the URL of the current browser page.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "browser_screenshot",
        "description": "Take a full-page screenshot of the current browser page and save to Desktop.",
        "parameters": {"type": "object", "properties": {
            "save_path": {"type": "string", "description": "Optional file path to save to."},
        }},
    }},
    {"type": "function", "function": {
        "name": "browser_find",
        "description": "Find specific text, a price, or information on the current browser page.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "What to look for on the page."},
        }, "required": ["query"]},
    }},
    {"type": "function", "function": {
        "name": "browser_close",
        "description": "Close the browser window.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Knowledge Base / RAG ─────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "ingest_doc",
        "description": "Add a document (PDF, DOCX, TXT, Markdown, CSV) to the personal knowledge base for later querying.",
        "parameters": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Full path to the document file."},
            "name":     {"type": "string", "description": "Optional friendly name for this document."},
        }, "required": ["filepath"]},
    }},
    {"type": "function", "function": {
        "name": "query_kb",
        "description": "Ask a question and get an AI answer based on ingested documents in the knowledge base.",
        "parameters": {"type": "object", "properties": {
            "question": {"type": "string", "description": "Natural language question to answer from the documents."},
            "top_k":    {"type": "integer", "description": "Number of document chunks to retrieve (default 5)."},
        }, "required": ["question"]},
    }},
    {"type": "function", "function": {
        "name": "summarise_doc",
        "description": "Summarise a document (PDF, DOCX, TXT). Ingests it automatically if not already in the knowledge base.",
        "parameters": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Full path to the document file."},
        }, "required": ["filepath"]},
    }},
    {"type": "function", "function": {
        "name": "list_docs",
        "description": "List all documents currently in the knowledge base.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "remove_doc",
        "description": "Remove a document from the knowledge base by name or ID.",
        "parameters": {"type": "object", "properties": {
            "name_or_id": {"type": "string", "description": "Document name or ID to remove."},
        }, "required": ["name_or_id"]},
    }},
    # ── Code Runner ──────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "run_python",
        "description": "Execute Python code in a safe subprocess sandbox. Returns stdout + stderr.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "Python source code to execute."},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "run_python_file",
        "description": "Run a Python script file (.py) by its file path.",
        "parameters": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Full path to the .py script."},
        }, "required": ["filepath"]},
    }},
    {"type": "function", "function": {
        "name": "run_powershell",
        "description": "Execute a PowerShell script/snippet and return the output.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "PowerShell code to execute."},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "run_nodejs",
        "description": "Execute JavaScript code via Node.js.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "JavaScript source code to execute."},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "run_script",
        "description": "Auto-detect and run a script file by extension (.py, .ps1, .bat, .cmd, .js).",
        "parameters": {"type": "object", "properties": {
            "filepath": {"type": "string", "description": "Full path to the script file."},
        }, "required": ["filepath"]},
    }},
    {"type": "function", "function": {
        "name": "eval_expression",
        "description": "Quickly evaluate a single Python expression and return the result (e.g. '2 ** 32' or 'len(\"hello\")').",
        "parameters": {"type": "object", "properties": {
            "expression": {"type": "string", "description": "A single Python expression to evaluate."},
        }, "required": ["expression"]},
    }},
    {"type": "function", "function": {
        "name": "list_packages",
        "description": "List all Python packages installed in the current environment.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "install_package",
        "description": "Install a Python package via pip.",
        "parameters": {"type": "object", "properties": {
            "package": {"type": "string", "description": "Package name (e.g. 'requests' or 'numpy>=1.24')."},
        }, "required": ["package"]},
    }},
    {"type": "function", "function": {
        "name": "check_syntax",
        "description": "Check Python code for syntax errors without executing it.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "Python source code to check."},
        }, "required": ["code"]},
    }},
    # ── Email Sending ────────────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "send_email",
        "description": "Compose and send an email to any address via SMTP.",
        "parameters": {"type": "object", "properties": {
            "to":      {"type": "string", "description": "Recipient email address."},
            "subject": {"type": "string", "description": "Email subject line."},
            "body":    {"type": "string", "description": "Email body text."},
        }, "required": ["to", "subject", "body"]},
    }},
    {"type": "function", "function": {
        "name": "reply_email",
        "description": "Reply to an email from a specific sender.",
        "parameters": {"type": "object", "properties": {
            "original_sender":  {"type": "string", "description": "Email address to reply to."},
            "original_subject": {"type": "string", "description": "Subject of the original email."},
            "body":             {"type": "string", "description": "Your reply text."},
        }, "required": ["original_sender", "original_subject", "body"]},
    }},
    {"type": "function", "function": {
        "name": "draft_email",
        "description": "Preview a drafted email before sending — shows the full draft for confirmation.",
        "parameters": {"type": "object", "properties": {
            "to":      {"type": "string"},
            "subject": {"type": "string"},
            "body":    {"type": "string"},
        }, "required": ["to", "subject", "body"]},
    }},
    {"type": "function", "function": {
        "name": "email_status",
        "description": "Check whether email sending is configured and ready (shows account and SMTP server).",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Meeting Transcription ────────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "start_transcription",
        "description": "Start recording and transcribing the current meeting or call from microphone.",
        "parameters": {"type": "object", "properties": {
            "label": {"type": "string", "description": "Label for the session file (e.g. 'standup', 'interview')."},
        }},
    }},
    {"type": "function", "function": {
        "name": "stop_transcription",
        "description": "Stop the active meeting transcription and save the file.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_transcript",
        "description": "Get the transcript from the last N minutes of the current meeting.",
        "parameters": {"type": "object", "properties": {
            "minutes": {"type": "integer", "description": "How many minutes back to retrieve (default 5)."},
        }},
    }},
    {"type": "function", "function": {
        "name": "search_transcript",
        "description": "Search the meeting transcript for a keyword or phrase.",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string", "description": "Word or phrase to search for."},
        }, "required": ["keyword"]},
    }},
    {"type": "function", "function": {
        "name": "transcript_status",
        "description": "Check whether transcription is active and how long it has been running.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "summarise_transcript",
        "description": "Summarise the full current meeting transcript — key points, decisions, action items.",
        "parameters": {"type": "object", "properties": {}},
    }},
    # ── Self-Learning Behaviour ───────────────────────────────────────────────
    {"type": "function", "function": {
        "name": "usage_report",
        "description": "Show a full analytics report of how JARVIS has been used — top features, peak hours, favourite topics.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "behaviour_insights",
        "description": "Get a brief 2-3 sentence insight summary from JARVIS's self-learned behaviour patterns.",
        "parameters": {"type": "object", "properties": {}},
    }},
]


# ── Brain ─────────────────────────────────────────────────────────────────────

class Brain:
    def __init__(self, memory: Memory, voice=None):
        # Priority: Ollama (local, zero-latency) → Groq (free cloud) → OpenAI
        if self._ollama_available():
            self.client      = OpenAI(api_key="ollama", base_url=OLLAMA_BASE_URL)
            self._model      = OLLAMA_MODEL
            self._fast_model = OLLAMA_MODEL   # same model — it's local, free, instant
            print(f"  [Brain] Engine → Ollama LOCAL GPU ⚡  —  {OLLAMA_MODEL}")
        elif GROQ_API_KEY:
            self.client      = OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)
            self._model      = GROQ_MODEL
            self._fast_model = "llama-3.1-8b-instant"
            print("  [Brain] Engine → Groq (free cloud)  —  " + GROQ_MODEL)
        else:
            self.client      = OpenAI(api_key=OPENAI_API_KEY)
            self._model      = OPENAI_MODEL
            self._fast_model = "gpt-4o-mini"
            print("  [Brain] Engine → OpenAI  —  " + OPENAI_MODEL)
        self.memory   = memory
        self.voice    = voice
        self.sys_ctrl = SystemControl()
        self.search   = WebSearch()

    def _ollama_available(self) -> bool:
        """Check if Ollama is running locally on port 11434."""
        if not OLLAMA_MODEL:
            return False
        try:
            import urllib.request
            urllib.request.urlopen("http://localhost:11434/api/tags", timeout=1)
            return True
        except Exception:
            return False

    # ── Greeting ──────────────────────────────────────────────────────────────

    def get_greeting(self) -> str:
        hour   = datetime.now().hour
        period = "morning" if hour < 12 else ("afternoon" if hour < 17 else "evening")
        name   = self.memory.get_user_info("name") or USER_NAME
        quips  = [
            f"Good {period}, {name}. All systems are online and fully operational. How may I assist you?",
            f"Good {period}, {name}. Ready and waiting — what's on the agenda?",
            f"Ah, good {period}, {name}. The systems are purring. What shall we tackle today?",
        ]
        import random
        return random.choice(quips)

    # ── Message Builder ───────────────────────────────────────────────────────

    def _build_messages(self, user_input: str) -> list:
        context = self.memory.get_context_summary()
        sys_content = SYSTEM_PROMPT
        if context:
            sys_content += f"\n\nPERSONAL CONTEXT (use this to personalise responses):\n{context}"
        messages = [{"role": "system", "content": sys_content}]
        messages.extend(self.memory.get_history(MAX_HISTORY))
        messages.append({"role": "user", "content": user_input})
        return messages

    # ── Tool Executor ─────────────────────────────────────────────────────────

    def _execute_tool(self, name: str, args: dict) -> str:
        # Record every tool call for self-learning
        try:
            _behaviour_module.record_command(name)
        except Exception:
            pass
        try:
            match name:
                # Web
                case "web_search":
                    return (self.search.news if args.get("search_type") == "news"
                            else self.search.search)(args["query"])
                # Screen
                case "take_screenshot":
                    return self.sys_ctrl.take_screenshot(args.get("filepath"))
                # Power
                case "lock_computer":
                    return self.sys_ctrl.lock_computer()
                case "shutdown_computer":
                    return self.sys_ctrl.shutdown_computer(args.get("delay", 30))
                case "restart_computer":
                    return self.sys_ctrl.restart_computer(args.get("delay", 30))
                case "cancel_shutdown":
                    return self.sys_ctrl.cancel_shutdown()
                # Volume
                case "set_volume":
                    return self.sys_ctrl.set_volume(args["level"])
                case "volume_up":
                    return self.sys_ctrl.volume_up(args.get("steps", 5))
                case "volume_down":
                    return self.sys_ctrl.volume_down(args.get("steps", 5))
                case "mute_toggle":
                    return self.sys_ctrl.mute_toggle()
                # Brightness
                case "set_brightness":
                    return self.sys_ctrl.set_brightness(args["level"])
                case "get_brightness":
                    return self.sys_ctrl.get_brightness()
                # Media
                case "media_play_pause":
                    return self.sys_ctrl.media_play_pause()
                case "media_next":
                    return self.sys_ctrl.media_next()
                case "media_previous":
                    return self.sys_ctrl.media_previous()
                case "media_stop":
                    return self.sys_ctrl.media_stop()
                # Wi-Fi
                case "wifi_control":
                    action = args.get("action", "status")
                    if action == "on":    return self.sys_ctrl.wifi_on()
                    if action == "off":   return self.sys_ctrl.wifi_off()
                    return self.sys_ctrl.wifi_status()
                # Bluetooth
                case "bluetooth_control":
                    action = args.get("action", "status")
                    if action == "on":    return self.sys_ctrl.bluetooth_on()
                    if action == "off":   return self.sys_ctrl.bluetooth_off()
                    return self.sys_ctrl.bluetooth_status()
                # Apps
                case "open_application":
                    return self.sys_ctrl.open_application(args["app_name"])
                case "close_application":
                    return self.sys_ctrl.close_application(args["app_name"])
                case "list_running_apps":
                    return self.sys_ctrl.list_running_apps()
                # Folders & Browser
                case "open_folder":
                    return self.sys_ctrl.open_folder(args["folder_path"])
                case "open_url":
                    return self.sys_ctrl.open_url(args["url"])
                case "web_search_browser":
                    return self.sys_ctrl.web_search_browser(args["query"])
                # System
                case "get_system_info":
                    return self.sys_ctrl.get_system_info()
                case "get_datetime":
                    return self.sys_ctrl.get_current_datetime()
                # Memory
                case "remember_fact":
                    self.memory.remember(args["key"], args["value"])
                    return f"Remembered: {args['key']} = {args['value']}"
                case "get_memories":
                    facts = self.memory.recall()
                    return json.dumps(facts, indent=2) if facts else "No memories stored yet."
                # Typing
                case "type_text":
                    return self.sys_ctrl.type_text(args["text"])
                # Messaging
                case "send_whatsapp":
                    return MessagingPlugin.send_whatsapp(args["phone_number"], args["message"])
                # Notifications
                case "send_notification":
                    return NotificationsPlugin.send_toast(args["title"], args["message"])
                case "get_system_alerts":
                    return NotificationsPlugin.get_system_alerts()
                # Reminders
                case "set_reminder":
                    return ReminderPlugin.set_reminder(args["message"], args["when"])
                case "set_timer":
                    return ReminderPlugin.set_timer(args["duration_minutes"], args.get("label", "Timer"))
                case "list_reminders":
                    return ReminderPlugin.list_reminders()
                case "cancel_reminder":
                    return ReminderPlugin.cancel_reminder(args["keyword"])
                # Notes
                case "take_note":
                    return NotesPlugin.take_note(args["title"], args["content"])
                case "read_notes":
                    return NotesPlugin.read_notes(args.get("keyword", ""))
                case "delete_note":
                    return NotesPlugin.delete_note(args["keyword"])
                # Weather
                case "get_weather":
                    return WeatherPlugin.get_weather(args.get("location", ""))
                # Screen reader
                case "read_screen":
                    return ScreenReader.read_screen(args.get("question", "Describe what is on my screen."))
                # Clipboard
                case "get_clipboard":
                    return self.sys_ctrl.get_clipboard()
                # Timetable
                case "save_timetable":
                    return self._save_timetable(args["title"], args["schedule"])
                # News
                case "get_news":
                    return NewsPlugin.get_news(
                        args.get("category", "top"),
                        int(args.get("count", 10)),
                    )
                # Focus mode
                case "start_focus":
                    return _focus_module.start_focus(args.get("task", "work"))
                case "stop_focus":
                    return _focus_module.stop_focus()
                case "check_focus":
                    return _focus_module.get_focus_status()
                # File operations
                case "find_file":
                    return FileOps.find_file(args["name"], args.get("folder", ""))
                case "read_file_text":
                    return FileOps.read_file_text(args["path"])
                case "list_folder":
                    return FileOps.list_folder(args.get("path", "desktop"))
                case "open_file":
                    return FileOps.open_file(args["path"])
                case "search_content":
                    return FileOps.search_content(
                        args["keyword"],
                        args.get("folder", ""),
                        args.get("extension", ""),
                    )
                # Translation
                case "translate_text":
                    return Translator.translate(
                        args["text"],
                        args["target"],
                        args.get("source", "auto"),
                    )
                # Calculator
                case "calculate":
                    return Calculator.calculate(args["expression"])
                case "convert_units":
                    return Calculator.convert_units(
                        float(args["value"]),
                        args["from_unit"],
                        args["to_unit"],
                    )
                # Export conversation
                case "export_conversation":
                    msgs = self._build_messages("")
                    return export_conversation(msgs)
                # Email
                case "read_emails":
                    return EmailReader.read_emails(int(args.get("count", 5)))
                case "email_count":
                    return EmailReader.get_unread_count()
                # Spotify / Media
                case "spotify_play":
                    return MediaControl.spotify_play(args.get("query", ""))
                case "spotify_pause":
                    return MediaControl.spotify_pause()
                case "spotify_next":
                    return MediaControl.spotify_next()
                case "spotify_previous":
                    return MediaControl.spotify_previous()
                case "now_playing":
                    return MediaControl.now_playing()
                case "spotify_queue":
                    return MediaControl.spotify_queue(args["query"])
                # Daily Briefing
                case "daily_briefing":
                    return get_briefing(args.get("location", ""))
                case "schedule_briefing":
                    return schedule_briefing(args.get("time_str", "08:00"))
                # Calendar
                case "get_today_events":
                    return CalendarPlugin.get_today_events()
                case "get_week_events":
                    return CalendarPlugin.get_week_events()
                # Pomodoro
                case "start_pomodoro":
                    return start_pomodoro(
                        int(args.get("work_min", 25)),
                        int(args.get("break_min", 5)),
                        int(args.get("cycles", 4)),
                    )
                case "stop_pomodoro":
                    return stop_pomodoro()
                case "pomodoro_status":
                    return pomodoro_status()
                # Vault
                case "vault_unlock":
                    return Vault.unlock(args["master_password"])
                case "vault_get":
                    return Vault.get_secret(args["name"])
                case "vault_add":
                    return Vault.add_secret(args["name"], args["value"])
                case "vault_list":
                    return Vault.list_secrets()
                case "vault_lock":
                    return Vault.lock()
                # Dictation
                case "dictate_text":
                    return Dictation.type_as_text(args["text"])
                # Diagnostics
                case "run_diagnostics":
                    return Diagnostics.run_full()
                case "quick_health":
                    return Diagnostics.quick_health()
                # Sleep / Hibernate
                case "sleep_computer":
                    return self.sys_ctrl.sleep_computer()
                case "hibernate_computer":
                    return self.sys_ctrl.hibernate_computer()
                # Alarm clock
                case "set_alarm":
                    return set_alarm(args["time_str"], args.get("label", ""), args.get("days", "daily"))
                case "list_alarms":
                    return list_alarms()
                case "cancel_alarm":
                    return cancel_alarm(args["keyword"])
                # Clipboard history
                case "clipboard_history":
                    return get_clipboard_history(int(args.get("count", 10)))
                case "search_clipboard":
                    return search_clipboard_history(args["keyword"])
                case "clear_clipboard_history":
                    return clear_clipboard_history()
                # Finance
                case "stock_price":
                    return Finance.stock_price(args["symbol"])
                case "crypto_price":
                    return Finance.crypto_price(args["symbol"])
                case "convert_currency":
                    return Finance.convert_currency(
                        float(args["amount"]),
                        args["from_currency"],
                        args["to_currency"],
                    )
                case "market_summary":
                    return Finance.market_summary()
                # Network tools
                case "ping_host":
                    return NetworkTools.ping(args["host"], int(args.get("count", 4)))
                case "get_ip_info":
                    return NetworkTools.get_ip_info()
                case "check_port":
                    return NetworkTools.check_port(args["host"], int(args["port"]))
                case "dns_lookup":
                    return NetworkTools.dns_lookup(args["domain"])
                case "speed_test":
                    return NetworkTools.speed_test()
                # System extras
                case "generate_password":
                    return SystemExtras.generate_password(
                        int(args.get("length", 16)),
                        bool(args.get("include_symbols", True)),
                    )
                case "generate_qr_code":
                    return SystemExtras.generate_qr_code(args["content"])
                case "countdown_to_date":
                    return SystemExtras.countdown_to_date(args["date_str"])
                case "hash_text":
                    return SystemExtras.hash_text(args["text"], args.get("algorithm", "sha256"))
                case "encode_base64":
                    return SystemExtras.encode_base64(args["text"])
                case "decode_base64":
                    return SystemExtras.decode_base64(args["text"])
                case "generate_uuid":
                    return SystemExtras.generate_uuid()
                case "word_definition":
                    return SystemExtras.word_definition(args["word"])
                case "world_time":
                    return SystemExtras.world_time(args["city"])
                case "random_number":
                    return SystemExtras.random_number(
                        int(args.get("min_val", 1)),
                        int(args.get("max_val", 100)),
                    )
                case "flip_coin":
                    return SystemExtras.flip_coin()
                case "roll_dice":
                    return SystemExtras.roll_dice(
                        int(args.get("sides", 6)),
                        int(args.get("count", 1)),
                    )
                case "text_transform":
                    return SystemExtras.text_transform(args["text"], args["style"])
                case "app_uptime":
                    return SystemExtras.app_uptime(args["app_name"])
                case "startup_programs":
                    return SystemExtras.startup_programs()
                case "wikipedia_summary":
                    return SystemExtras.wikipedia_summary(args["query"])
                # Process management
                case "kill_process":
                    return self.sys_ctrl.kill_process(args["name_or_pid"])
                case "top_processes":
                    return self.sys_ctrl.get_top_processes(
                        int(args.get("count", 10)),
                        args.get("sort_by", "memory"),
                    )
                # ── Screen Vision ─────────────────────────────────────────
                case "analyse_screen":
                    return analyse_screen(args.get("prompt", "Describe everything on this screen in detail."))
                case "describe_active_window":
                    return describe_active_window(args.get("prompt", "Describe what this application is showing."))
                case "read_screen_text":
                    return read_screen_text(args.get("prompt", "Extract and list all text visible on screen."))
                case "analyse_region":
                    return analyse_region(
                        int(args["x1"]), int(args["y1"]),
                        int(args["x2"]), int(args["y2"]),
                        args.get("prompt", "What is shown in this region?"),
                    )
                # ── Browser Automation ────────────────────────────────────
                case "browser_open":
                    return _browser.open_url(args["url"])
                case "browser_search":
                    return _browser.web_search_browser(args["query"], args.get("engine", "google"))
                case "browser_click":
                    return _browser.click_element(args["selector"])
                case "browser_type":
                    return _browser.type_in_field(args["selector"], args["text"])
                case "browser_scroll":
                    return _browser.scroll_page(args.get("direction", "down"), int(args.get("amount", 3)))
                case "browser_back":
                    return _browser.go_back()
                case "browser_forward":
                    return _browser.go_forward()
                case "browser_text":
                    return _browser.get_page_text()
                case "browser_title":
                    return _browser.get_page_title()
                case "browser_url":
                    return _browser.get_current_url()
                case "browser_screenshot":
                    return _browser.screenshot_page(args.get("save_path"))
                case "browser_find":
                    return _browser.find_on_page(args["query"])
                case "browser_close":
                    return _browser.close_browser()
                # ── Knowledge Base / RAG ──────────────────────────────────
                case "ingest_doc":
                    return ingest_document(args["filepath"], args.get("name"))
                case "query_kb":
                    return query_knowledge_base(args["question"], int(args.get("top_k", 5)))
                case "summarise_doc":
                    return summarise_document(args["filepath"])
                case "list_docs":
                    return list_documents()
                case "remove_doc":
                    return remove_document(args["name_or_id"])
                # ── Code Runner ───────────────────────────────────────────
                case "run_python":
                    return run_python(args["code"])
                case "run_python_file":
                    return run_python_file(args["filepath"])
                case "run_powershell":
                    return run_powershell(args["code"])
                case "run_nodejs":
                    return run_nodejs(args["code"])
                case "run_script":
                    return run_script_file(args["filepath"])
                case "eval_expression":
                    return evaluate_expression(args["expression"])
                case "list_packages":
                    return list_installed_packages()
                case "install_package":
                    return install_package(args["package"])
                case "check_syntax":
                    return check_syntax(args["code"])
                # ── Email Sending ─────────────────────────────────────────
                case "send_email":
                    result = send_email(args["to"], args["subject"], args["body"])
                    _behaviour_module.record_command("send_email")
                    return result
                case "reply_email":
                    result = reply_to_email(
                        args["original_sender"],
                        args["original_subject"],
                        args["body"],
                    )
                    _behaviour_module.record_command("reply_email")
                    return result
                case "draft_email":
                    return draft_email(args["to"], args["subject"], args["body"])
                case "email_status":
                    return email_status()
                # ── Meeting Transcription ─────────────────────────────────
                case "start_transcription":
                    return start_transcription(args.get("label", "meeting"))
                case "stop_transcription":
                    return stop_transcription()
                case "get_transcript":
                    return get_recent_transcript(int(args.get("minutes", 5)))
                case "search_transcript":
                    return search_transcript(args["keyword"])
                case "transcript_status":
                    return transcription_status()
                case "summarise_transcript":
                    return summarise_transcript()
                # ── Self-Learning Behaviour ───────────────────────────────
                case "usage_report":
                    return _behaviour_module.get_usage_report()
                case "behaviour_insights":
                    return _behaviour_module.get_insights()
                case _:
                    return f"Unknown tool: {name}"
        except Exception as e:
            return f"Tool error ({name}): {e}"

    def _save_timetable(self, title: str, schedule: str) -> str:
        """Save a timetable as a text file on the Desktop."""
        import os
        desktop  = os.path.join(os.path.expanduser("~"), "Desktop")
        os.makedirs(desktop, exist_ok=True)
        safe     = "".join(c for c in title if c.isalnum() or c in " _-").strip()
        filepath = os.path.join(desktop, f"{safe}.txt")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"{title}\n" + "=" * len(title) + "\n\n")
            f.write(schedule)
        return f"Timetable '{title}' saved to your Desktop, sir."

    # ── Streaming Process (primary — used by full duplex pipeline) ────────────

    def process_streaming(self, user_input: str) -> Iterator[str]:
        """
        Stream GPT-4o response tokens.
        • Pure conversation → tokens flow instantly to TTS (ultra-low latency)
        • Tool calls → execute tools, then stream the narration
        Yields str tokens that the TTS engine reads as they arrive.
        """
        if not user_input.strip():
            yield "I didn't catch that, sir. Could you repeat?"
            return

        self.memory.add_conversation("user", user_input)
        messages = self._build_messages(user_input)

        try:
            stream = self.client.chat.completions.create(
                model=self._model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=1024,
                temperature=0.85,
                stream=True,
            )

            full_text       = ""
            tool_buf: dict  = {}
            has_tools       = False

            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta

                # ── Accumulate tool calls ─────────────────────────────────────
                if delta.tool_calls:
                    has_tools = True
                    for tc in delta.tool_calls:
                        i = tc.index
                        if i not in tool_buf:
                            tool_buf[i] = {"id": "", "function": {"name": "", "arguments": ""}}
                        if tc.id:
                            tool_buf[i]["id"] = tc.id
                        if tc.function:
                            if tc.function.name:
                                tool_buf[i]["function"]["name"] += tc.function.name
                            if tc.function.arguments:
                                tool_buf[i]["function"]["arguments"] += tc.function.arguments

                # ── Stream text directly to TTS ───────────────────────────────
                elif delta.content:
                    full_text += delta.content
                    yield delta.content

            # ── Execute tools and stream the follow-up narration ──────────────
            if has_tools:
                tool_results = []
                for i in sorted(tool_buf.keys()):
                    tc   = tool_buf[i]
                    name = tc["function"]["name"]
                    try:
                        args = json.loads(tc["function"]["arguments"])
                    except Exception:
                        args = {}
                    print(f"\033[33m  [Tool] {name}  {args}\033[0m")
                    result = self._execute_tool(name, args)
                    tool_results.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result,
                    })

                # Build follow-up messages
                followup_messages = messages + [
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id":       tool_buf[i]["id"],
                                "type":     "function",
                                "function": tool_buf[i]["function"],
                            }
                            for i in sorted(tool_buf.keys())
                        ],
                    }
                ] + tool_results

                # Stream the final narration
                follow_stream = self.client.chat.completions.create(
                    model=self._model,
                    messages=followup_messages,
                    max_tokens=512,
                    temperature=0.85,
                    stream=True,
                )
                final_text = ""
                for chunk in follow_stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        token = chunk.choices[0].delta.content
                        final_text += token
                        yield token

                saved = final_text or full_text
            else:
                saved = full_text

            self.memory.add_conversation("assistant", saved)
            # Auto-learn in background — doesn't add latency
            self._auto_learn(user_input, saved)

        except Exception as e:
            err = f"I encountered a system error, sir: {e}"
            yield err
            self.memory.add_conversation("assistant", err)

    # ── Non-Streaming Process (text mode / fallback) ──────────────────────────

    def process(self, user_input: str) -> str:
        """Synchronous wrapper around process_streaming. Used for terminal-only mode."""
        return "".join(self.process_streaming(user_input))

    # ── Auto-Learning ─────────────────────────────────────────────────────────

    def _auto_learn(self, user_input: str, response: str):
        """
        Run in background after each exchange.
        Extracts personal facts/preferences and stores them silently.
        Zero added latency — fully async.
        """
        def _extract():
            try:
                prompt = (
                    "Extract any personal facts, preferences, names, or important details "
                    "from this conversation worth remembering long-term.\n"
                    "Return JSON: {\"facts\": [{\"key\": \"...\", \"value\": \"...\"}]} "
                    "or {\"facts\": []} if nothing notable.\n"
                    "Keys must be short, lowercase, snake_case.\n\n"
                    f"User: {user_input}\n"
                    f"Assistant: {response}"
                )
                # response_format only supported by OpenAI/Groq — not all Ollama models
                kwargs = dict(
                    model=self._fast_model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=200,
                    temperature=0,
                )
                if not self._ollama_available():
                    kwargs["response_format"] = {"type": "json_object"}
                resp = self.client.chat.completions.create(**kwargs)
                raw  = resp.choices[0].message.content
                # Extract JSON from response (Ollama may wrap it in markdown)
                import re
                match = re.search(r'\{.*\}', raw, re.DOTALL)
                if not match:
                    return
                data = json.loads(match.group())
                for fact in data.get("facts", []):
                    k, v = fact.get("key", ""), fact.get("value", "")
                    if k and v:
                        self.memory.remember(k, v)
            except Exception:
                pass  # Silent — never interrupt the main flow

        threading.Thread(target=_extract, daemon=True, name="AutoLearn").start()
