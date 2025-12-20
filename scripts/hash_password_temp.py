"""
Temporary script to convert admin123 to bcrypt hash
"""

import bcrypt


def _truncate_password(password: str) -> bytes:
    """Truncate password to 72 bytes, ensuring valid UTF-8"""
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        # Truncate to 72 bytes, but ensure we don't break UTF-8 sequences
        truncated = password_bytes[:72]
        # Remove any incomplete UTF-8 sequences at the end
        while truncated and (truncated[-1] & 0xC0) == 0x80:
            truncated = truncated[:-1]
        return truncated
    return password_bytes


def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt directly (bcrypt has a 72-byte limit)"""
    # Ensure password is a string
    if not isinstance(password, str):
        password = str(password)

    # Truncate to 72 bytes if necessary, ensuring valid UTF-8
    password_bytes = _truncate_password(password)

    # Use bcrypt directly to avoid passlib's initialization issues
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


if __name__ == "__main__":
    password = "admin123"
    hashed = get_password_hash(password)
    print(f"Password: {password}")
    print(f"Bcrypt Hash: {hashed}")
