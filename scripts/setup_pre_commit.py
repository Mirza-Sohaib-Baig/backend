"""
Script to set up pre-commit hooks for code formatting and linting
"""

import subprocess
import sys
from pathlib import Path


def main():
    """Set up pre-commit hooks"""
    backend_dir = Path(__file__).parent.parent

    print("Setting up pre-commit hooks...")
    print("=" * 50)

    # Install pre-commit
    print("\n1. Installing pre-commit...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "pre-commit"],
            check=True,
            cwd=backend_dir,
        )
        print("✓ Pre-commit installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install pre-commit: {e}")
        sys.exit(1)

    # Install pre-commit hooks
    print("\n2. Installing pre-commit hooks...")
    try:
        subprocess.run(
            ["pre-commit", "install"],
            check=True,
            cwd=backend_dir,
        )
        print("✓ Pre-commit hooks installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install hooks: {e}")
        sys.exit(1)

    # Run pre-commit on all files (optional)
    print("\n3. Running pre-commit on all files...")
    try:
        subprocess.run(
            ["pre-commit", "run", "--all-files"],
            check=False,  # Don't fail if there are issues
            cwd=backend_dir,
        )
        print("✓ Pre-commit check completed")
    except Exception as e:
        print(f"⚠ Pre-commit check had issues: {e}")
        print("  You can run 'pre-commit run --all-files' manually later")

    print("\n" + "=" * 50)
    print("Pre-commit setup complete!")
    print("\nThe following hooks will run on commit:")
    print("  - Black (code formatting)")
    print("  - isort (import sorting)")
    print("  - Pylint (code linting)")
    print("  - Various file checks (trailing whitespace, etc.)")
    print("\nTo run hooks manually: pre-commit run --all-files")


if __name__ == "__main__":
    main()
