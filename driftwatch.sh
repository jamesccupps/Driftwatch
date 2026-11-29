#!/bin/sh
# Driftwatch from source on Linux or macOS: ./driftwatch.sh opens the window; ./driftwatch.sh --cli --help for the
# command line.
cd "$(dirname "$0")" || exit 1
if [ "$1" = "--cli" ]; then shift; exec "${PYTHON:-python3}" driftwatch.py "$@"; fi
for py in "${PYTHON:-python3}" python3 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))" 2>/dev/null; then
    exec "$py" driftwatch_gui.py "$@"
  fi
done
echo "Driftwatch's window needs Python 3.10+ with Tk."
echo "  Debian/Ubuntu: sudo apt install python3-tk     Fedora: sudo dnf install python3-tkinter"
echo "  macOS: the python.org installer includes Tk."
echo "The command line needs no Tk:  ./driftwatch.sh --cli --help"
exit 1
