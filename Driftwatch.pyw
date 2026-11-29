# Double-click to open Driftwatch without a console window (Windows, with Python from python.org installed).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driftwatch_gui import main  # noqa: E402

main()
