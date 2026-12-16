"""Double-click this file on Windows to open Reactive Room without a console.

Requires an installed Python desktop interpreter with tkinter. The wizard
handles the optional isolated depth-model dependencies after launch.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from projection_mapping.reactive_room_desktop import main

if __name__ == "__main__":
    main()
