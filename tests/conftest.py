# tests/conftest.py

"""
Pytest configuration and shared fixtures for tests.
"""

import sys
from pathlib import Path

# Add parent directory to path to import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))
