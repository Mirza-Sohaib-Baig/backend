"""
Generate a secure secret key for JWT tokens

This script generates a cryptographically secure random secret key suitable for JWT signing.
"""

import secrets
import sys


def generate_secret_key(length: int = 32) -> str:
    """
    Generate a secure random secret key
    
    Args:
        length: Length of the key in bytes (default: 32 bytes = 256 bits)
        
    Returns:
        A URL-safe base64-encoded secret key
    """
    # Generate random bytes
    key_bytes = secrets.token_bytes(length)
    
    # Convert to URL-safe base64 string
    import base64
    key = base64.urlsafe_b64encode(key_bytes).decode('utf-8')
    
    return key


def generate_hex_secret_key(length: int = 64) -> str:
    """
    Generate a secure random secret key in hexadecimal format
    
    Args:
        length: Length of the key in hex characters (default: 64 = 32 bytes = 256 bits)
        
    Returns:
        A hexadecimal secret key
    """
    return secrets.token_hex(length // 2)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Generate a secure JWT secret key")
    parser.add_argument(
        "--format",
        choices=["base64", "hex"],
        default="base64",
        help="Output format (default: base64)"
    )
    parser.add_argument(
        "--length",
        type=int,
        default=32,
        help="Key length in bytes for base64, or hex characters for hex (default: 32 bytes / 64 hex)"
    )
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Copy to clipboard (requires pyperclip)"
    )
    
    args = parser.parse_args()
    
    if args.format == "base64":
        key = generate_secret_key(args.length)
    else:
        key = generate_hex_secret_key(args.length)
    
    print(f"\nGenerated Secret Key ({args.format}):")
    print("=" * 60)
    print(key)
    print("=" * 60)
    print(f"\nLength: {len(key)} characters")
    print(f"Entropy: ~{len(key) * 4} bits")
    
    # Try to copy to clipboard
    if args.copy:
        try:
            import pyperclip
            pyperclip.copy(key)
            print("\n✓ Secret key copied to clipboard!")
        except ImportError:
            print("\n⚠ pyperclip not installed. Install with: pip install pyperclip")
        except Exception as e:
            print(f"\n⚠ Could not copy to clipboard: {e}")
    
    print("\nAdd this to your .env file:")
    print(f"SECRET_KEY={key}\n")

