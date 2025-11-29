"""
Test script for HousingWire authentication
This will test the authentication and create the session file
"""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Force output flushing
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

from app.scrapers.housingwire_auth import setup_authentication
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def main():
    """Test HousingWire authentication"""
    print("=" * 60)
    print("Testing HousingWire Authentication")
    print("=" * 60)
    
    # Get configuration
    session_file = settings.HOUSINGWIRE_SESSION_FILE
    token_url = settings.HOUSINGWIRE_TOKEN_URL
    email = settings.HOUSINGWIRE_EMAIL
    token = settings.HOUSINGWIRE_TOKEN
    
    print(f"\nConfiguration:")
    print(f"  Session File: {session_file or 'Not set'}")
    print(f"  Token URL: {token_url or 'Not set'}")
    print(f"  Email: {email or 'Not set'}")
    print(f"  Token: {'***' if token else 'Not set'}")
    print()
    
    # Check if at least one method is configured
    if not (session_file or token_url or (email and token)):
        print("❌ ERROR: No authentication credentials configured!")
        print("\nPlease set at least one of the following in your .env file:")
        print("  - HOUSINGWIRE_TOKEN_URL (recommended)")
        print("  - HOUSINGWIRE_SESSION_FILE (for loading existing session)")
        print("  - HOUSINGWIRE_EMAIL and HOUSINGWIRE_TOKEN")
        return False
    
    # Set default session file if not provided
    if not session_file:
        session_file = "session.txt"
        print(f"⚠️  No session file specified, using default: {session_file}")
    
    # Setup authentication
    print("\n" + "=" * 60)
    print("Attempting Authentication...")
    print("=" * 60)
    
    auth = setup_authentication(
        session=None,  # Will create a new session
        session_file=session_file,
        token_url=token_url,
        email=email,
        token=token
    )
    
    # Check result
    print("\n" + "=" * 60)
    print("Authentication Result")
    print("=" * 60)
    
    if auth.is_authenticated:
        print("✅ Authentication SUCCESSFUL!")
        print(f"\nSession saved to: {os.path.abspath(session_file)}")
        
        # Show session info
        session_info = auth.get_session_info()
        print(f"\nSession Info:")
        print(f"  Authenticated: {session_info['is_authenticated']}")
        print(f"  Cookies: {len(session_info['cookies'])} cookie(s)")
        if session_info['cookies']:
            print("  Cookie names:", ", ".join(session_info['cookies'].keys()))
        
        return True
    else:
        print("❌ Authentication FAILED!")
        print("\nPossible reasons:")
        print("  - Token URL expired or invalid")
        print("  - Email/token combination incorrect")
        print("  - Network connectivity issues")
        print("  - HousingWire authentication requirements changed")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

