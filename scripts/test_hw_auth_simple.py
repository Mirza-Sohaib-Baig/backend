#!/usr/bin/env python
"""Simple test for HousingWire auth"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

print("Starting test...", flush=True)

try:
    from app.core.config import settings
    print(f"Config loaded. TOKEN_URL: {settings.HOUSINGWIRE_TOKEN_URL}", flush=True)
    print(f"SESSION_FILE: {settings.HOUSINGWIRE_SESSION_FILE}", flush=True)
    
    if not settings.HOUSINGWIRE_TOKEN_URL:
        print("ERROR: HOUSINGWIRE_TOKEN_URL not set in .env file!", flush=True)
        print("Please set it to: https://www.housingwire.com/?passwordless_token=BQVjhTteiIZLGOn9t6gofq", flush=True)
        sys.exit(1)
    
    from app.scrapers.housingwire_auth import setup_authentication
    import requests
    
    print("Setting up authentication...", flush=True)
    session = requests.Session()
    
    auth = setup_authentication(
        session=session,
        session_file=settings.HOUSINGWIRE_SESSION_FILE or "session.txt",
        token_url=settings.HOUSINGWIRE_TOKEN_URL,
        email=settings.HOUSINGWIRE_EMAIL,
        token=settings.HOUSINGWIRE_TOKEN
    )
    
    print(f"Authentication result: {auth.is_authenticated}", flush=True)
    
    if auth.is_authenticated:
        print("SUCCESS! Session file should be created.", flush=True)
        session_file = settings.HOUSINGWIRE_SESSION_FILE or "session.txt"
        if os.path.exists(session_file):
            print(f"Session file exists at: {os.path.abspath(session_file)}", flush=True)
        else:
            print(f"WARNING: Session file not found at: {os.path.abspath(session_file)}", flush=True)
    else:
        print("FAILED: Authentication did not succeed.", flush=True)
        print("Check the logs for more details.", flush=True)
        
except Exception as e:
    print(f"ERROR: {e}", flush=True)
    import traceback
    traceback.print_exc()
    sys.exit(1)

