# Mac Assistant GUI

This project is a simple graphical interface for a macOS automation assistant.
It provides a chat‑like window where you can type commands such as
“Open Safari” or “Search cat videos” and executes them on your Mac.  If the
assistant cannot understand or complete the request, it will ask for
clarification or display an error message.

## Features

| Action                      | Example command                                     | Description                                                |
|-----------------------------|------------------------------------------------------|------------------------------------------------------------|
| **Open an application**     | `Open Safari`                                        | Launches the specified application                        |
| **Search the web**          | `Open Chrome and search cat videos`                 | Opens the browser and performs a Google search            |
| **Create a calendar event** | `Create calendar event on August 7, 2025 17:00 called Meeting` | Adds a one‑hour event to the Home calendar                 |
| **Run a Terminal command**  | `Run ls -la`                                         | Opens Terminal and executes the provided shell command    |

The assistant uses simple pattern matching to parse commands.  You can extend
this behavior by adding more patterns or by integrating a language model
(see **Extending the Assistant** below).

## Requirements

* **macOS** – ``osascript`` must be available for AppleScript execution.
* **Python 3.7+** with **Tkinter**.  Tkinter is typically bundled with
  Python on macOS.  If it is missing, install it via Homebrew:
  `brew install python-tk`.

## Setup and Usage

1. Clone or download this repository.
2. Optionally edit ``passwords.config`` to include API keys for LLMs (OpenAI,
   Anthropic, etc.) if you wish to enable advanced command parsing.  For
   example:

   ```
   OPENAI_API_KEY=sk-...yourkey...
   ```

3. From the ``mac_assistant_gui`` directory, run the application:

   ```bash
   python3 main.py
   ```

4. A window will appear with a conversation pane and an input box.  Type a
   command and press **Return** or click **Send**.  The assistant will
   attempt to perform the action and display a response.

## Extending the Assistant

The default parser (in ``parser.py``) uses regular expressions to recognize
commands.  If you add an ``OPENAI_API_KEY`` entry to ``passwords.config``,
``parse_command`` will attempt to use OpenAI's chat completion API to
interpret commands before falling back to regex.  This enables more natural
language support.  See the comments in ``parser.py`` for details.

To add new actions, modify ``parser.py`` to detect the command and update
``main.py`` to handle the new action by calling appropriate functions in
``assistant.py`` or your own modules.

## Disclaimer

This project is a prototype for educational purposes.  Running arbitrary
AppleScript commands can have unintended side effects.  Review the code
carefully and modify it for your needs before using it on your system.