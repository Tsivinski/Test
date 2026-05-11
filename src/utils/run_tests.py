#!/usr/bin/env python3
# run_tests.py - Test runner script
import os
import subprocess
import sys


def run_tests():
    """Run all tests"""
    print("🧪 Running PDF Check Auth Bot Tests")
    print("=" * 50)

    # Change to project directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    # Run pytest
    cmd = [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short", "--color=yes"]

    try:
        result = subprocess.run(cmd, check=True)
        print("\n✅ All tests passed!")
        return 0
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Tests failed with exit code {e.returncode}")
        return e.returncode


if __name__ == "__main__":
    sys.exit(run_tests())
