# TinyTask-like Automation App (Python)

This is a lightweight, offline TinyTask-style automation program for Windows. It records mouse movement, mouse clicks, and keyboard input, then replays them with accurate timing.

## Features

- Record mouse movement, clicks, and keyboard presses.
- Save and load macros as JSON files.
- Replay macros with timing preserved.
- Simple Tkinter UI with five buttons (Record, Play, Stop, Save macro, Load macro).

## Requirements

- Windows 10/11
- Python 3.9+

Install dependencies:

```bash
pip install pyautogui pynput
```

## Run the app

```bash
python tinytask_app.py
```

## Usage

1. **Record**: Click "Record" and perform your actions.
2. **Stop**: Click "Stop" to finish recording.
3. **Play**: Click "Play" to replay the recorded macro.
4. **Save macro**: Save the recording to a `.json` file.
5. **Load macro**: Load a previously saved macro.

## Notes

- `pyautogui.FAILSAFE = True` enables moving the mouse to the top-left corner to stop playback.
- The app runs entirely offline and stores macros locally.
