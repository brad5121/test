"""
TinyTask-like automation app for Windows.

Features:
- Record mouse movement, mouse clicks, and keyboard presses.
- Save and load recordings to/from a JSON file.
- Replay recordings with timing preserved.
- Minimal Tkinter UI with Record / Play / Stop / Save / Load buttons.

Dependencies:
    pip install pyautogui pynput
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import pyautogui
from pynput import keyboard, mouse
import tkinter as tk
from tkinter import filedialog, messagebox

pyautogui.FAILSAFE = True

EventType = Literal[
    "mouse_move",
    "mouse_click",
    "mouse_scroll",
    "key_press",
    "key_release",
]


@dataclass
class MacroEvent:
    """A single recorded input event with timing."""

    event_type: EventType
    timestamp: float
    data: Dict[str, Any]


class MacroRecorder:
    """Record mouse/keyboard input events with relative timestamps."""

    def __init__(self) -> None:
        self._events: List[MacroEvent] = []
        self._start_time: Optional[float] = None
        self._mouse_listener: Optional[mouse.Listener] = None
        self._keyboard_listener: Optional[keyboard.Listener] = None

    @property
    def events(self) -> List[MacroEvent]:
        return list(self._events)

    def start(self) -> None:
        self._events.clear()
        self._start_time = time.monotonic()

        self._mouse_listener = mouse.Listener(
            on_move=self._on_move,
            on_click=self._on_click,
            on_scroll=self._on_scroll,
        )
        self._keyboard_listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )

        self._mouse_listener.start()
        self._keyboard_listener.start()

    def stop(self) -> None:
        if self._mouse_listener:
            self._mouse_listener.stop()
        if self._keyboard_listener:
            self._keyboard_listener.stop()

    def _elapsed(self) -> float:
        if self._start_time is None:
            return 0.0
        return time.monotonic() - self._start_time

    def _add_event(self, event_type: EventType, data: Dict[str, Any]) -> None:
        self._events.append(MacroEvent(event_type, self._elapsed(), data))

    def _on_move(self, x: int, y: int) -> None:
        self._add_event("mouse_move", {"x": x, "y": y})

    def _on_click(self, x: int, y: int, button: mouse.Button, pressed: bool) -> None:
        self._add_event(
            "mouse_click",
            {"x": x, "y": y, "button": button.name, "pressed": pressed},
        )

    def _on_scroll(self, x: int, y: int, dx: int, dy: int) -> None:
        self._add_event("mouse_scroll", {"x": x, "y": y, "dx": dx, "dy": dy})

    def _on_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        self._add_event("key_press", {"key": self._serialize_key(key)})

    def _on_release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        self._add_event("key_release", {"key": self._serialize_key(key)})

    @staticmethod
    def _serialize_key(key: keyboard.Key | keyboard.KeyCode) -> str:
        if isinstance(key, keyboard.Key):
            return f"Key.{key.name}"
        if key.char:
            return key.char
        return str(key)


class MacroPlayer:
    """Replay a list of macro events with timing preserved."""

    def __init__(self) -> None:
        self._stop_flag = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def stop(self) -> None:
        self._stop_flag.set()

    def play(self, events: List[MacroEvent]) -> None:
        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._playback, args=(events,), daemon=True)
        self._thread.start()

    def _playback(self, events: List[MacroEvent]) -> None:
        if not events:
            return

        start_time = time.monotonic()
        for event in events:
            if self._stop_flag.is_set():
                break

            wait_time = event.timestamp - (time.monotonic() - start_time)
            if wait_time > 0:
                time.sleep(wait_time)

            if self._stop_flag.is_set():
                break

            self._dispatch(event)

    def _dispatch(self, event: MacroEvent) -> None:
        data = event.data
        if event.event_type == "mouse_move":
            pyautogui.moveTo(data["x"], data["y"])
        elif event.event_type == "mouse_click":
            button = data["button"]
            if data["pressed"]:
                pyautogui.mouseDown(x=data["x"], y=data["y"], button=button)
            else:
                pyautogui.mouseUp(x=data["x"], y=data["y"], button=button)
        elif event.event_type == "mouse_scroll":
            pyautogui.scroll(data["dy"], x=data["x"], y=data["y"])
        elif event.event_type in {"key_press", "key_release"}:
            key = self._deserialize_key(data["key"])
            if event.event_type == "key_press":
                pyautogui.keyDown(key)
            else:
                pyautogui.keyUp(key)

    @staticmethod
    def _deserialize_key(key: str) -> str:
        if key.startswith("Key."):
            return key.split(".", 1)[1]
        return key


def save_macro(path: Path, events: List[MacroEvent]) -> None:
    payload = [asdict(event) for event in events]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_macro(path: Path) -> List[MacroEvent]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [
        MacroEvent(
            event_type=item["event_type"],
            timestamp=item["timestamp"],
            data=item["data"],
        )
        for item in payload
    ]


class TinyTaskApp:
    """Tkinter UI for controlling recording and playback."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("TinyTask (Python)")
        self.root.resizable(False, False)

        self.recorder = MacroRecorder()
        self.player = MacroPlayer()
        self.recording = False
        self.current_events: List[MacroEvent] = []

        self.status_var = tk.StringVar(value="Ready.")

        self._build_ui()

    def _build_ui(self) -> None:
        frame = tk.Frame(self.root, padx=16, pady=16)
        frame.pack()

        button_width = 14
        tk.Button(
            frame,
            text="Record",
            width=button_width,
            command=self.start_recording,
        ).grid(row=0, column=0, padx=6, pady=6)

        tk.Button(
            frame,
            text="Play",
            width=button_width,
            command=self.play_macro,
        ).grid(row=0, column=1, padx=6, pady=6)

        tk.Button(
            frame,
            text="Stop",
            width=button_width,
            command=self.stop_all,
        ).grid(row=0, column=2, padx=6, pady=6)

        tk.Button(
            frame,
            text="Save macro",
            width=button_width,
            command=self.save_macro_dialog,
        ).grid(row=1, column=0, padx=6, pady=6)

        tk.Button(
            frame,
            text="Load macro",
            width=button_width,
            command=self.load_macro_dialog,
        ).grid(row=1, column=1, padx=6, pady=6)

        status_label = tk.Label(frame, textvariable=self.status_var, fg="#333")
        status_label.grid(row=2, column=0, columnspan=3, pady=(12, 0))

    def start_recording(self) -> None:
        if self.recording:
            messagebox.showinfo("Already recording", "Recording is already in progress.")
            return
        self.recording = True
        self.status_var.set("Recording... Press Stop when finished.")
        self.recorder.start()

    def stop_all(self) -> None:
        if self.recording:
            self.recorder.stop()
            self.current_events = self.recorder.events
            self.recording = False
            self.status_var.set(f"Recording stopped. {len(self.current_events)} events captured.")
        else:
            self.player.stop()
            self.status_var.set("Playback stopped.")

    def play_macro(self) -> None:
        if self.recording:
            messagebox.showwarning("Recording in progress", "Stop recording before playback.")
            return
        if not self.current_events:
            messagebox.showwarning("No macro", "Record or load a macro first.")
            return
        self.status_var.set("Playing back macro...")
        self.player.play(self.current_events)

    def save_macro_dialog(self) -> None:
        if not self.current_events:
            messagebox.showwarning("No macro", "Record or load a macro before saving.")
            return
        path = filedialog.asksaveasfilename(
            title="Save macro",
            defaultextension=".json",
            filetypes=[("Macro JSON", "*.json")],
        )
        if path:
            save_macro(Path(path), self.current_events)
            self.status_var.set(f"Saved macro to {path}.")

    def load_macro_dialog(self) -> None:
        path = filedialog.askopenfilename(
            title="Load macro",
            filetypes=[("Macro JSON", "*.json")],
        )
        if path:
            self.current_events = load_macro(Path(path))
            self.status_var.set(f"Loaded macro with {len(self.current_events)} events.")


def main() -> None:
    root = tk.Tk()
    app = TinyTaskApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
