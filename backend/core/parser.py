"""
parser.py
==========

Command parsing logic for the Mac Assistant.  The ``parse_command`` function
accepts a raw user instruction and returns a tuple ``(action, params)`` that
describes what the assistant should do.

The function first attempts to call OpenAI’s chat completion API if an
``OPENAI_API_KEY`` is provided in the configuration dictionary.  It uses
function calling to map the natural language input to one of the supported
actions.  If the API call fails or produces invalid output, the function
falls back to a series of regular expressions to handle a limited set of
commands.

Supported actions:

* ``open_app`` – Launch an application.  ``params`` contains ``app_name``.
* ``search`` – Perform a web search.  ``params`` contains ``query`` and
  optionally ``browser``.
* ``calendar`` – Create a calendar event.  ``params`` contains ``title`` and
  ``date_str``.
* ``terminal`` – Run a Terminal command.  ``params`` contains ``command``.

If no action can be determined, the function returns ``(None, None)``.
"""

from __future__ import annotations

import json
import re
from typing import Dict, Optional, Tuple, Any

# ActionParams is used for backward compatibility with the legacy
# ``parse_command`` API.  The newer ``parse_commands`` function returns a
# list of ``(action, params)`` pairs but ``parse_command`` still returns
# only the first element of that list.
ActionParams = Tuple[Optional[str], Optional[Dict[str, Any]]]

# When parsing multiple actions, we return a list of tuples describing each
# action and its parameter dictionary.  See ``parse_commands`` for details.
MultiActionParams = Tuple[str, Dict[str, Any]]


def parse_command(user_input: str, config: Dict[str, str]) -> ActionParams:
    """Parse a user instruction into a single action and parameters.

    Args:
        user_input: Raw natural language command from the user.
        config: Configuration dictionary.  If it contains an ``OPENAI_API_KEY``
            entry, the parser will attempt to use OpenAI’s API first.

    Returns:
        A tuple ``(action, params)``.  ``action`` may be ``'open_app'``,
        ``'search'``, ``'calendar'``, ``'terminal'``, or ``None`` if the
        instruction is not recognized.  ``params`` is a dictionary of
        arguments for the action or ``None`` if no action is found.
    """
    text = user_input.strip()
    if not text:
        return None, None
    # Reuse the multi‑command parser and return the first action only for
    # backwards compatibility.  If no actions are found, return (None, None).
    actions = parse_commands(user_input, config)
    if actions:
        return actions[0]
    return None, None


def parse_commands(user_input: str, config: Dict[str, str]) -> list[MultiActionParams]:
    """Parse a user instruction into one or more actions.

    The assistant now supports chaining commands in a single sentence using
    connectors like "and" or "then".  This function attempts to identify
    multiple actions by first consulting the OpenAI API (if configured) and
    then falling back to a regex‑based parser for each command.  It returns
    a list of ``(action, params)`` tuples in the order they should be
    executed.

    Args:
        user_input: Raw natural language command from the user.
        config: Configuration dictionary.  If an ``OPENAI_API_KEY`` entry
            exists, the parser will attempt to use OpenAI's function calling
            API to interpret complex instructions.

    Returns:
        A list of tuples.  Each tuple contains the name of the action
        (e.g. ``"open_app"``) and a parameter dictionary.  If no actions
        can be determined, the list will be empty.
    """
    text = (user_input or "").strip()
    if not text:
        return []
    # Attempt to use OpenAI's function calling API if available.  We let
    # OpenAI handle multiple function calls by returning a single function
    # invocation; if that fails we proceed to manual parsing.  Note: the
    # built‑in function calling in OpenAI currently handles only a single
    # function call, so we still need to manually split commands.
    api_key_open = config.get("OPENAI_API_KEY")
    api_key_gem = config.get("GEMINI_API_KEY")
    if api_key_open:
        action, params = _parse_with_openai(text, api_key_open)
        if action:
            return [(action, params)]
    elif api_key_gem:
        print("running gemini")
        action, params = _parse_with_gemini(text, api_key_gem)
        print(f"action: {action}")
        if action:
            return [(action, params)]
    print("gemini failed")
    # Manual parsing: handle more complex inputs by recognising special
    # patterns and splitting on connectors.  This block constructs a list
    # of actions to execute sequentially.
    actions: list[MultiActionParams] = []
    # Special handling for "open <browser> and search <query>".  If the
    # instruction begins with this pattern, treat it as a single search
    # action using the specified browser, but allow additional commands
    # after the search.  For example, "open Chrome and search cats and run ls"
    # should search for "cats" in Chrome and then run "ls".
    m_special = re.match(
        r"(?:please\s+|could you\s+|can you\s+|would you\s+|could you please\s+|can you please\s+|would you please\s+)?open\s+([\w\s.]+?)\s+and\s+search\s+(.+)",
        text,
        flags=re.IGNORECASE,
    )
    if m_special:
        browser_raw = m_special.group(1)
        rest = m_special.group(2)
        browser_name = " ".join(word.capitalize() for word in browser_raw.split())
        # Split the remainder on connectors to isolate the search query and any additional commands
        connector_pattern = re.compile(r"\b(?:and|then|also)\b", re.IGNORECASE)
        parts = [p.strip() for p in connector_pattern.split(rest) if p.strip()]
        if parts:
            # The first part is the search query
            query = parts[0]
            actions.append(("search", {"browser": browser_name, "query": query}))
            # Any additional parts are further commands; parse them individually
            for part in parts[1:]:
                act, params = _parse_single(part)
                if act:
                    actions.append((act, params))
        return actions
    # Otherwise attempt to split by simple connectors like "and", "then", and
    # "also".  We avoid splitting on commas or semicolons to prevent
    # interference with dates or other content.  The split is case
    # insensitive and trims whitespace.
    split_pattern = re.compile(r"\b(?:and|then|also)\b", re.IGNORECASE)
    segments = [s.strip() for s in split_pattern.split(text) if s.strip()]
    to_parse = segments if len(segments) > 1 else [text]
    for segment in to_parse:
        act, params = _parse_single(segment)
        if act:
            actions.append((act, params))
    # Post‑process: If the first action is opening an application and the
    # second is a search with the default browser (Safari), update the
    # search to use the specified application and remove the open action.
    if len(actions) >= 2:
        first_action, first_params = actions[0]
        second_action, second_params = actions[1]
        if (
            first_action == "open_app"
            and second_action == "search"
            and second_params.get("browser", "Safari").lower() == "safari"
        ):
            browser_name = first_params.get("app_name")
            if browser_name:
                second_params["browser"] = browser_name
                actions.pop(0)
    return actions


def _parse_single(command: str) -> ActionParams:
    """Parse a single command using regex patterns.

    This function recognises a small set of imperative statements.  It
    supports optional polite prefixes ("please", "could you", etc.) and
    returns an action name and parameters if a command is identified.
    Recognised actions include opening applications, performing web
    searches, creating calendar events, running Terminal commands, and
    sending Messages.  If no pattern matches, ``(None, None)`` is
    returned.

    Args:
        command: The command text to parse.

    Returns:
        A tuple ``(action, params)`` or ``(None, None)``.
    """
    if not command:
        return None, None
    stripped = command.strip()
    lower = stripped.lower()
    # Common polite prefixes; allow any of them to precede the verb.  We
    # capture the remainder after the prefix for subsequent matching.
    polite_prefix = r"(?:please\s+|could you\s+|can you\s+|would you\s+|could you please\s+|can you please\s+|would you please\s+)?"
    # open application pattern
    m_open = re.fullmatch(polite_prefix + r"open\s+([\w\s.]+)", lower)
    if m_open:
        app_raw = m_open.group(1)
        # Title‑case each word to match macOS application names
        app_name = " ".join(word.capitalize() for word in app_raw.split())
        return "open_app", {"app_name": app_name}
    # open <browser> and search <query> (this special case is handled earlier)
    # search pattern: search for something using a browser or default
    m_search = re.fullmatch(polite_prefix + r"search\s+(?:for\s+)?(.+)", lower)
    if m_search:
        query = stripped.split(None, 1)[-1].strip()
        return "search", {"browser": "Safari", "query": query}
    # create calendar event pattern
    m_calendar = re.match(polite_prefix + r"create\s+calendar\s+event\s+(?:on\s+)?(.+?)\s+called\s+(.+)", lower)
    if m_calendar:
        # Capture groups: group(1) contains the date string, group(2) the title.
        date_part = m_calendar.group(1).strip()
        title_part = m_calendar.group(2).strip()
        return "calendar", {"date_str": date_part, "title": title_part}
    # run terminal command pattern
    m_run = re.fullmatch(polite_prefix + r"run\s+(.+)", lower)
    if m_run:
        # Extract the command from the original string after the word "run"
        idx = stripped.lower().find("run")
        command_part = stripped[idx + 3:].strip()
        return "terminal", {"command": command_part}
    # send message pattern: send message to recipient message
    m_message = re.fullmatch(polite_prefix + r"send\s+(?:a\s+)?message\s+to\s+(.+)", lower)
    if m_message:
        # We need to extract the recipient and message from the original string.  We
        # locate the phrase "send" and then parse accordingly.  Split on
        # "message to".
        # Find "message to" in a case‑insensitive manner.
        match = re.search(r"message\s+to", lower)
        if match:
            after = stripped[match.end():].lstrip()
            # The first word(s) up to a space before the message text is the
            # recipient.  We'll separate recipient and message by the first
            # space after the recipient.  We assume the message begins after
            # the recipient's name and a space.  If no space is present,
            # treat the entire remainder as the recipient and send an empty
            # message.
            parts = after.split(None, 1)
            recipient = parts[0].strip() if parts else after
            message = parts[1].strip() if len(parts) > 1 else ""
            return "message", {"recipient": recipient, "message": message}
    return None, None


def _parse_open_and_search(user_input: str) -> Optional[MultiActionParams]:
    """Special case parser for "open <browser> and search <query>".

    Returns a single search action if the input matches this pattern.  The
    caller should check for this before attempting to split the command.
    """
    stripped = user_input.strip()
    lower = stripped.lower()
    m = re.match(r"(?:please\s+|could you\s+|can you\s+|would you\s+)?open\s+([\w\s.]+)\s+and\s+search\s+(.+)", lower)
    if m:
        browser_raw = m.group(1)
        query_raw = m.group(2)
        browser_name = " ".join(word.capitalize() for word in browser_raw.split())
        return ("search", {"browser": browser_name, "query": query_raw.strip()})
    return None

def _parse_with_gemini(user_input: str, api_key: str) -> ActionParams:
    try:
        import google.generativeai as genai
        import re, json

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash-lite")

        prompt = f"""
You are a macOS assistant command parser. Your job is to convert the user's instruction into a JSON object with this structure:

{{
  "action": "<one of: open_app, search, calendar, terminal, message>",
  "params": {{
    ... fields required by the action ...
  }}
}}

Supported actions:

1. open_app – Open an application
   → {{ "action": "open_app", "params": {{ "app_name": "Safari" }} }}

2. search – Perform a YouTube search in a browser
   → If user says "search for X", convert X into a YouTube search URL like:
     https://www.youtube.com/results?search_query=X (use + instead of spaces)
   → If they say "search for cats in Chrome", set browser = "Chrome"

3. calendar – Create an event
   → {{ "action": "calendar", "params": {{ "title": "Lunch", "date_str": "Friday 2pm" }} }}

4. terminal – Run a shell command
   → {{ "action": "terminal", "params": {{ "command": "ls -la" }} }}

5. message – Send an iMessage
   → {{ "action": "message", "params": {{ "recipient": "John", "message": "hey there" }} }}

Only return valid JSON — no markdown, no code blocks, no extra commentary.

Now parse this:
Instruction: {user_input}
"""

        response = model.generate_content(prompt)
        content = response.text.strip()
        print("[Gemini raw response]:", content)

        # Extract raw JSON
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
        json_str = match.group(1) if match else content
        parsed = json.loads(json_str)

        print("[Gemini] Parsed action:", parsed)
        return parsed.get("action"), parsed.get("params")

    except Exception as e:
        print("[Gemini error]", e)
        return None, None




def _parse_with_openai(user_input: str, api_key: str) -> ActionParams:
    """Attempt to parse the command with OpenAI function calling.

    This helper constructs a call to the OpenAI chat completion API with
    function descriptions matching the supported actions.  If parsing fails
    (for example, due to network errors or invalid responses), the function
    returns ``(None, None)``.

    Args:
        user_input: Input text to parse.
        api_key: OpenAI API key.

    Returns:
        ``(action, params)`` or ``(None, None)`` on failure.
    """
    try:
        import openai
    except ImportError:
        return None, None
    try:
        openai.api_key = api_key
        messages = [
            {
                "role": "system",
                "content": "You are a command parser.  Given a user's instruction, call the appropriate function with JSON arguments.",
            },
            {"role": "user", "content": user_input},
        ]
        functions = [
            {
                "name": "open_app",
                "description": "Open a macOS application by name",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "app_name": {"type": "string"},
                    },
                    "required": ["app_name"],
                },
            },
            {
                "name": "search",
                "description": "Search the web via a browser",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "browser": {"type": "string"},
                        "query": {"type": "string"},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "calendar",
                "description": "Create a calendar event",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "date_str": {"type": "string"},
                    },
                    "required": ["title", "date_str"],
                },
            },
            {
                "name": "terminal",
                "description": "Run a Terminal command",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string"},
                    },
                    "required": ["command"],
                },
            },
            {
                "name": "message",
                "description": "Send a text message via iMessage",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "recipient": {"type": "string"},
                        "message": {"type": "string"},
                    },
                    "required": ["recipient", "message"],
                },
            },
        ]
        response = openai.ChatCompletion.create(
            model="gpt-4-turbo",
            messages=messages,
            functions=functions,
            function_call="auto",
        )
        func_call = response["choices"][0]["message"].get("function_call")
        if not func_call:
            return None, None
        name = func_call.get("name")
        raw_args = func_call.get("arguments", "{}")
        try:
            args = json.loads(raw_args)
        except Exception:
            return None, None
        if name == "open_app":
            return "open_app", {"app_name": args.get("app_name")}
        if name == "search":
            return "search", {
                "browser": args.get("browser", "Safari"),
                "query": args.get("query"),
            }
        if name == "calendar":
            return "calendar", {
                "title": args.get("title"),
                "date_str": args.get("date_str"),
            }
        if name == "terminal":
            return "terminal", {"command": args.get("command")}
        if name == "message":
            return "message", {
                "recipient": args.get("recipient"),
                "message": args.get("message"),
            }
        return None, None
    except Exception:
        return None, None