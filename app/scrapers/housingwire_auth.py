"""
HousingWire authentication module
Handles passwordless token-based authentication for HousingWire
"""

import re
import os
from typing import Optional, Dict, Any
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup, Tag

from app.core.logging_config import get_logger

logger = get_logger(__name__)


class HousingWireAuth:
    """Handles passwordless token-based authentication for HousingWire"""
    
    def __init__(self, session: Optional[requests.Session] = None):
        self.session = session or requests.Session()
        self.is_authenticated = False
        self.login_url = "https://www.housingwire.com/wp-login.php"
        self.base_url = "https://www.housingwire.com"
        
    def get_login_page(self) -> Optional[Dict[str, Any]]:
        """Get the login page to extract any necessary tokens or nonces"""
        try:
            response = self.session.get(self.login_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract common WordPress nonces and tokens
            nonce = soup.find('input', {'name': '_wpnonce'})
            nonce_value = nonce.get('value') if nonce and isinstance(nonce, Tag) else ''
            
            # Look for other potential tokens
            redirect_to = soup.find('input', {'name': 'redirect_to'})
            redirect_value = redirect_to.get('value') if redirect_to and isinstance(redirect_to, Tag) else self.base_url
            
            return {
                'nonce': nonce_value,
                'redirect_to': redirect_value,
                'cookies': dict(self.session.cookies)
            }
        except Exception as e:
            logger.error(f"Error getting login page: {e}")
            return None
    
    def login_with_token(self, token_url: str) -> bool:
        """Login using a token-based URL (magic link, email token, etc.)"""
        try:
            logger.info(f"Attempting login with token URL: {token_url}")
            
            # Visit the token URL
            response = self.session.get(token_url, timeout=30, allow_redirects=True)
            response.raise_for_status()
            
            # Check if we're now authenticated
            if self.check_authentication():
                logger.info("Successfully authenticated with token!")
                return True
            else:
                logger.warning("Token authentication failed")
                return False
                
        except Exception as e:
            logger.error(f"Error during token authentication: {e}")
            return False
    
    def login_with_email_token(self, email: str, token: str) -> bool:
        """Login using email and token combination"""
        try:
            # Get login page first
            login_data = self.get_login_page()
            if not login_data:
                return False
            
            # Prepare login form data
            form_data = {
                'log': email,
                'pwd': token,  # Token as password
                '_wpnonce': login_data['nonce'],
                'redirect_to': login_data['redirect_to'],
                'wp-submit': 'Log In'
            }
            
            # Submit login form
            response = self.session.post(
                self.login_url,
                data=form_data,
                timeout=30,
                allow_redirects=True
            )
            response.raise_for_status()
            
            # Check if login was successful
            if self.check_authentication():
                logger.info("Successfully authenticated with email and token!")
                return True
            else:
                logger.warning("Email/token authentication failed")
                return False
                
        except Exception as e:
            logger.error(f"Error during email/token authentication: {e}")
            return False
    
    def check_authentication(self) -> bool:
        """Check if the current session is authenticated"""
        try:
            # First check cookies for authentication tokens (fastest check)
            # WordPress typically uses cookies like: wordpress_logged_in_*, wordpress_*, wp_*
            auth_cookie_patterns = [
                'wordpress_logged_in',
                'wordpress_',
                'wp_',
                'auth_token',
                'session_id',
                'logged_in',
                'authentication'
            ]
            
            for cookie_name in self.session.cookies.keys():
                cookie_lower = cookie_name.lower()
                if any(pattern in cookie_lower for pattern in auth_cookie_patterns):
                    logger.debug(f"Found authentication cookie: {cookie_name}")
                    self.is_authenticated = True
                    return True
            
            # If no auth cookies found, check the page content
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()
            
            # Check for authentication indicators in the response
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Look for logout link (indicates we're logged in)
            logout_link = soup.find('a', href=re.compile(r'logout|log-out|sign-out', re.I))
            if logout_link:
                logger.debug("Found logout link, user is authenticated")
                self.is_authenticated = True
                return True
            
            # Look for user-specific elements
            user_menu = soup.find('div', class_=re.compile(r'user|account|profile', re.I))
            if user_menu:
                logger.debug("Found user menu, user is authenticated")
                self.is_authenticated = True
                return True
            
            # Check for "My Account" or similar links
            account_link = soup.find('a', string=re.compile(r'my account|account|profile', re.I))
            if account_link:
                logger.debug("Found account link, user is authenticated")
                self.is_authenticated = True
                return True
            
            logger.debug("No authentication indicators found")
            return False
            
        except Exception as e:
            logger.error(f"Error checking authentication: {e}")
            return False
    
    def get_session_info(self) -> Dict[str, Any]:
        """Get current session information"""
        return {
            'is_authenticated': self.is_authenticated,
            'cookies': dict(self.session.cookies),
            'headers': dict(self.session.headers)
        }
    
    def save_session(self, filename: str = 'session_data.txt') -> bool:
        """Save session data for later use"""
        try:
            session_data = self.get_session_info()
            os.makedirs(os.path.dirname(filename) if os.path.dirname(filename) else '.', exist_ok=True)
            with open(filename, 'w') as f:
                f.write(f"is_authenticated={session_data['is_authenticated']}\n")
                for cookie_name, cookie_value in session_data['cookies'].items():
                    f.write(f"cookie_{cookie_name}={cookie_value}\n")
            logger.info(f"Session saved to {filename}")
            return True
        except Exception as e:
            logger.error(f"Error saving session: {e}")
            return False
    
    def load_session(self, filename: str = 'session_data.txt') -> bool:
        """Load session data from file"""
        try:
            if not os.path.exists(filename):
                logger.warning(f"Session file {filename} not found")
                return False
            
            with open(filename, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('cookie_'):
                        parts = line.split('=', 1)
                        if len(parts) == 2:
                            cookie_name = parts[0].replace('cookie_', '')
                            cookie_value = parts[1]
                            self.session.cookies.set(cookie_name, cookie_value)
            
            # Check if loaded session is still valid
            if self.check_authentication():
                logger.info("Successfully loaded and validated session")
                return True
            else:
                logger.warning("Loaded session is invalid or expired")
                return False
                
        except FileNotFoundError:
            logger.warning(f"Session file {filename} not found")
            return False
        except Exception as e:
            logger.error(f"Error loading session: {e}")
            return False


def setup_authentication(
    session: Optional[requests.Session] = None,
    session_file: Optional[str] = None,
    token_url: Optional[str] = None,
    email: Optional[str] = None,
    token: Optional[str] = None
) -> HousingWireAuth:
    """
    Set up authentication based on configuration
    
    Priority order:
    1. Session file (if exists and valid)
    2. Token URL
    3. Email/Token
    4. None (proceed without authentication)
    """
    auth = HousingWireAuth(session)
    
    # Try session file first (highest priority)
    if session_file and os.path.exists(session_file):
        logger.info(f"Attempting to load existing session from: {session_file}")
        if auth.load_session(session_file):
            logger.info("Successfully loaded and validated existing session")
            return auth
        else:
            logger.warning("Failed to load session, trying other methods...")
    
    # Try token URL
    if token_url:
        logger.info("Attempting token URL authentication...")
        if auth.login_with_token(token_url):
            # Save session if file is provided, or use default location
            save_path = session_file or 'session.txt'
            if auth.save_session(save_path):
                logger.info(f"Token authentication successful, session saved to {save_path}")
            else:
                logger.warning("Token authentication successful but failed to save session")
            return auth
        else:
            logger.warning("Token URL authentication failed")
    
    # Try email/token
    if email and token:
        logger.info("Attempting email/token authentication...")
        if auth.login_with_email_token(email, token):
            # Save session if file is provided, or use default location
            save_path = session_file or 'session.txt'
            if auth.save_session(save_path):
                logger.info(f"Email/token authentication successful, session saved to {save_path}")
            else:
                logger.warning("Email/token authentication successful but failed to save session")
            return auth
        else:
            logger.warning("Email/token authentication failed")
    
    logger.warning("No authentication credentials found or authentication failed - proceeding without login")
    return auth

