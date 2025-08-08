from __future__ import annotations

import threading
import tkinter as tk
from tkinter import scrolledtext

from core.assistant import (
    load_config,
    open_application,
    search_web,
    create_calendar_event,
    run_terminal_command,
    send_message,
    AppleScriptError,
)
from core.parser import parse_commands


class MacAssistantApp:
    """Graphical user interface for the macOS assistant."""

    def __init__(self) -> None:
        # Load configuration values (API keys, etc.)
        self.config = load_config()

        # Initialize root window
        self.root = tk.Tk()
        self.root.title("Mac Assistant")

        # Apply a light, modern colour palette
        self.root.configure(bg="#fafafa")

        # Create a scrolled text widget for conversation history.  We use
        # light backgrounds and dark text for better legibility.  The
        # ``highlightthickness`` and ``borderwidth`` parameters remove
        # unnecessary borders for a cleaner look.
        self.chat_log = scrolledtext.ScrolledText(
            self.root,
            wrap=tk.WORD,
            state=tk.DISABLED,
            width=80,
            height=20,
            bg="#ffffff",
            fg="#333333",
            insertbackground="#333333",
            highlightthickness=0,
            borderwidth=0,
            font=("Helvetica", 12),
        )
        self.chat_log.pack(padx=20, pady=20, fill=tk.BOTH, expand=True)

        # Frame for input and button, with subtle border to separate from chat
        self.input_frame = tk.Frame(self.root, bg="#f0f0f0", highlightthickness=1, highlightbackground="#d0d0d0")
        self.input_frame.pack(padx=20, pady=(0, 20), fill=tk.X)

        # StringVar for entry
        self.entry_var = tk.StringVar()
        self.entry = tk.Entry(
            self.input_frame,
            textvariable=self.entry_var,
            bg="#ffffff",
            fg="#333333",
            insertbackground="#333333",
            highlightthickness=1,
            highlightbackground="#d0d0d0",
            highlightcolor="#007aff",
            borderwidth=0,
            font=("Helvetica", 12),
        )
        self.entry.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=8)
        # Bind Return key to sending
        self.entry.bind("<Return>", self._on_send)

        # Send button with rounded appearance by using a canvas shape.  Tkinter
        # buttons do not natively support border radius, but adjusting the
        # padding and colours produces a softer look.
        self.send_button = tk.Button(
            self.input_frame,
            text="Send",
            command=self._on_send,
            bg="#007aff",
            fg="#ffffff",
            activebackground="#005bb5",
            activeforeground="#ffffff",
            borderwidth=0,
            font=("Helvetica", 12, "bold"),
            padx=16,
            pady=8,
        )
        self.send_button.pack(side=tk.RIGHT, padx=10, pady=8)

        # Initial greeting
        self._add_message("Assistant: Hello! How can I help you today?")

    def _add_message(self, message: str) -> None:
        """Append a line of text to the chat log."""
        self.chat_log.configure(state=tk.NORMAL)
        self.chat_log.insert(tk.END, message + "\n")
        self.chat_log.configure(state=tk.DISABLED)
        self.chat_log.see(tk.END)

    def _on_send(self, event: object = None) -> None:
        """Handle the send action for the entry and button."""
        text = self.entry_var.get().strip()
        if not text:
            return
        self.entry_var.set("")
        self._add_message(f"You: {text}")
        # Process command in a separate thread
        threading.Thread(target=self._handle_command, args=(text,), daemon=True).start()

    def _handle_command(self, text: str) -> None:
        """Parse and execute the user command."""
        # Parse the user's text into possibly multiple actions
        actions = parse_commands(text, self.config)
        if not actions:
            self._add_message("Assistant: Sorry, I didn't understand that command. Could you rephrase?")
            return
        for action, params in actions:
            try:
                if action == "open_app":
                    app_name = params.get("app_name") or ""
                    open_application(app_name)
                    self._add_message(f"Assistant: Opened {app_name}.")
                elif action == "search":
                    query = params.get("query") or ""
                    browser = params.get("browser") or "Safari"
                    search_web(query, browser)
                    self._add_message(f"Assistant: Searching for '{query}' in {browser}.")
                elif action == "calendar":
                    title = params.get("title") or "Untitled"
                    date_str = params.get("date_str") or ""
                    create_calendar_event(title, date_str)
                    self._add_message(f"Assistant: Created calendar event '{title}' on {date_str}.")
                elif action == "terminal":
                    command = params.get("command") or ""
                    run_terminal_command(command)
                    self._add_message(f"Assistant: Running command '{command}' in Terminal.")
                elif action == "message":
                    recipient = params.get("recipient") or ""
                    msg = params.get("message") or ""
                    send_message(recipient, msg)
                    self._add_message(f"Assistant: Sent your message to {recipient}.")
                else:
                    self._add_message("Assistant: That feature is not supported yet. Please try another command.")
            except AppleScriptError as e:
                self._add_message(f"Assistant: Error executing command: {e}")
            except Exception as e:
                self._add_message(f"Assistant: An unexpected error occurred: {e}")

    def run(self) -> None:
        """Start the Tkinter event loop."""
        self.root.mainloop()


if __name__ == "__main__":
    app = MacAssistantApp()
    app.run()