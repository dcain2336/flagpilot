#!/usr/bin/env python3
# FlagPilot demo launcher: the one command that starts the demo web app.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# Usage: python3 run_demo.py
# Then open http://127.0.0.1:8765/ in a browser.
# Mock mode (no key needed) is the default; set FLAGSMITH_API_KEY for live mode.

# Import os so the launcher can find the state directory from the environment.
import os
# Import sys so the launcher can add this directory to the import path.
import sys

# Add this file's directory to the import path so "flagpilot" can be imported.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the server entry point from the package.
from flagpilot.server import main

# Run the server when this file is executed directly.
if __name__ == "__main__":
    # Hand control to the server's main function.
    main()
