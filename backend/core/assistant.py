"""
assistant.py
===============

Helper functions for executing macOS tasks and loading configuration.
This module can be imported safely on non‑macOS systems; however, any
attempt to run AppleScript will raise ``AppleScriptError`` if ``osascript``
is not available.

If you plan to extend the assistant with large language models or web APIs,
store your API keys in ``passwords.config`` in this directory.  The
``load_config`` function reads that file and returns a dictionary of key–value
pairs.  Keys that are not present will default to an empty string.
"""

from __future__ import annotations

import os
import subprocess
from typing import Dict


class AppleScriptError(Exception):
    """Exception raised when an AppleScript command fails."""
    pass


def load_config(config_path: str = "passwords.config") -> Dict[str, str]:
    """Load key=value pairs from a configuration file.

    Args:
        config_path: Path to the configuration file relative to the current
            working directory.  Defaults to ``passwords.config``.

    Returns:
        A dictionary containing configuration entries.  Missing files
        result in an empty dictionary.
    """
    config: Dict[str, str] = {}
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf‑8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, value = line.split("=", 1)
                    config[key.strip()] = value.strip()
    return config


def _run_applescript(script: str) -> None:
    """Internal helper to execute AppleScript via ``osascript``.

    Args:
        script: AppleScript code to run.

    Raises:
        AppleScriptError: If the command cannot be executed or returns a
        non‑zero exit code.
    """
    try:
        result = subprocess.run([
            "osascript",
            "-e",
            script,
        ], capture_output=True, text=True)
        if result.returncode != 0:
            message = result.stderr.strip() or result.stdout.strip() or "Unknown AppleScript error"
            raise AppleScriptError(message)
    except FileNotFoundError:
        raise AppleScriptError(
            "osascript not found. This assistant must run on macOS to execute AppleScript commands."
        )


def open_application(app_name: str) -> None:
    """Activate a macOS application.

    Args:
        app_name: Name of the application (e.g. ``"Safari"``).

    Raises:
        AppleScriptError: If the command fails to run.
    """
    sanitized = app_name.strip().replace("\"", "")
    script = f'tell application "{sanitized}" to activate'
    _run_applescript(script)


def search_web(query: str, browser: str = "Safari") -> None:
    """Perform a Google search in the specified browser.

    Args:
        query: Search terms.
        browser: Browser application name.  Defaults to ``"Safari"``.

    Raises:
        AppleScriptError: If the command fails to run.
    """
    import urllib.parse
    encoded_query = urllib.parse.quote(query)
    url = f"https://www.google.com/search?q={encoded_query}"
    browser_name = browser.strip().replace("\"", "")
    script = "\n".join([
        f'tell application "{browser_name}"',
        "    activate",
        f'    open location "{url}"',
        "end tell",
    ])
    _run_applescript(script)


def create_calendar_event(title: str, date_str: str) -> None:
    """Create a one‑hour event on the Home calendar.

    Args:
        title: Event title.
        date_str: Start date/time string interpretable by AppleScript
            (e.g. ``"August 7, 2025 17:00"``).

    Raises:
        AppleScriptError: If the command fails to run.
    """
    safe_title = title.replace("\"", "\"")
    script = f'''
set theDate to date "{date_str}"
tell application "Calendar"
    activate
    tell calendar "Home"
        make new event at end with properties {{summary:"{safe_title}", start date:theDate, end date:theDate + (1 * hours)}}
    end tell
end tell
'''
    _run_applescript(script)


def run_terminal_command(command: str) -> None:
    """Execute a shell command in Terminal.

    Args:
        command: Shell command to run.

    Raises:
        AppleScriptError: If the command fails to run.
    """
    safe_command = command.replace("\"", "\\\"")
    script = f'tell application "Terminal" to do script "{safe_command}"'
    _run_applescript(script)

def send_message(recipient: str, message: str) -> None:
    """Send a text message using the macOS Messages (iMessage) application.

    This helper leverages AppleScript to compose and deliver a message to a
    buddy in Messages.  It activates the Messages app, finds the first
    iMessage service, and addresses the message to a buddy with the provided
    display name or handle.  If multiple buddies share the same name, this
    script will target the first match.  The user must be signed into
    iMessage on the machine for delivery to succeed.

    Args:
        recipient: The name, phone number, or email of the contact.
        message: The body of the message to send.

    Raises:
        AppleScriptError: If the AppleScript fails (for example, if
            Messages is not available or the recipient cannot be found).
    """
    # Escape any double quotes in the inputs to prevent AppleScript errors.
    safe_recipient = recipient.replace('"', '')
    safe_message = message.replace('"', '\\"')
    # Compose the AppleScript. We use a here‑doc style string for clarity.
    script = f'''
tell application "Messages"
    activate
    -- Select the first iMessage service (assumes the user is signed in)
    set targetService to first service whose service type = iMessage
    -- Look up the buddy by name/handle
    set targetBuddy to buddy "{safe_recipient}" of targetService
    -- Send the message content
    send "{safe_message}" to targetBuddy
end tell
'''
    _run_applescript(script)