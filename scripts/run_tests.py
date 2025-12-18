# scripts/run_tests.py

"""
Test runner script for WaitWise project.
Run all tests or specific test modules.
"""

import subprocess
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def run_tests(test_path=None, verbose=True, coverage=False):
    """
    Run pytest tests.

    Args:
        test_path: Specific test file or directory to run (default: all tests)
        verbose: Whether to show verbose output
        coverage: Whether to run with coverage report
    """
    import sys

    # Use the same Python interpreter
    cmd = [sys.executable, "-m", "pytest"]

    if verbose:
        cmd.append("-v")

    if coverage:
        cmd.extend(["--cov=src", "--cov-report=html", "--cov-report=term"])

    if test_path:
        cmd.append(test_path)
    else:
        cmd.append("tests/")

    print("=" * 60)
    print("RUNNING TESTS")
    print("=" * 60)
    print(f"Command: {' '.join(cmd)}\n")

    result = subprocess.run(cmd, cwd=Path(__file__).parent.parent)

    return result.returncode


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run WaitWise tests")
    parser.add_argument(
        "test_path",
        nargs="?",
        help="Specific test file or module to run (e.g., tests/test_features.py)",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="Run in quiet mode (less verbose)"
    )
    parser.add_argument(
        "-c", "--coverage", action="store_true", help="Run with coverage report"
    )

    args = parser.parse_args()

    exit_code = run_tests(
        test_path=args.test_path, verbose=not args.quiet, coverage=args.coverage
    )

    sys.exit(exit_code)
