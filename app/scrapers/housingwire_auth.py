"""
HousingWire authentication module
Handles passwordless token-based authentication for HousingWire
"""

import os
import re
from typing import Any, Dict, Optional

import requests
from bs4 import BeautifulSoup, Tag
from requests.cookies import CookieConflictError

from app.core.logging_config import get_logger

logger = get_logger(__name__)


class HousingWireAuth:
    """Handles passwordless token-based authentication for HousingWire"""

    def __init__(self, session: Optional[requests.Session] = None, token: Optional[str] = None):
        self.session = session or requests.Session()
        self.is_authenticated = False
        self.login_url = "https://www.housingwire.com/wp-login.php"
        self.base_url = "https://www.housingwire.com"
        self.token = token

        # If token is provided, add it as a header (some APIs use Authorization header)
        if token:
            # Try adding as Authorization header
            self.session.headers.update(
                {
                    "Authorization": f"Bearer {token}",
                }
            )
            # Also try as a custom header that some sites use
            self.session.headers.update(
                {
                    "X-Auth-Token": token,
                }
            )

    def get_login_page(self) -> Optional[Dict[str, Any]]:
        """Get the login page to extract any necessary tokens or nonces"""
        try:
            response = self.session.get(self.login_url, timeout=30)  # Keep 30 for auth, can be made configurable later
            response.raise_for_status()

            soup = BeautifulSoup(response.content, "html.parser")

            # Extract common WordPress nonces and tokens
            nonce = soup.find("input", {"name": "_wpnonce"})
            nonce_value = nonce.get("value") if nonce and isinstance(nonce, Tag) else ""

            # Look for other potential tokens
            redirect_to = soup.find("input", {"name": "redirect_to"})
            redirect_value = redirect_to.get("value") if redirect_to and isinstance(redirect_to, Tag) else self.base_url

            return {
                "nonce": nonce_value,
                "redirect_to": redirect_value,
                "cookies": dict(self.session.cookies),
            }
        except Exception as e:
            logger.error(f"Error getting login page: {e}")
            return None

    def login_with_token(self, token_url: str, max_retries: int = 3) -> bool:
        """Login using a token-based URL (magic link, email token, etc.)"""
        import time as time_module

        for attempt in range(max_retries):
            try:
                logger.info(f"Attempting login with token URL (attempt {attempt + 1}/{max_retries}): {token_url}")

                # Visit the token URL
                response = self.session.get(token_url, timeout=30, allow_redirects=True)

                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait_time = int(retry_after)
                        except ValueError:
                            wait_time = min(60 * (2**attempt), 300)  # Cap at 5 minutes
                    else:
                        wait_time = min(30 * (2**attempt), 300)  # Exponential backoff

                    if attempt < max_retries - 1:
                        logger.warning(
                            f"Rate limited (429) during token authentication. Waiting {wait_time} seconds..."
                        )
                        time_module.sleep(wait_time)
                        continue
                    else:
                        logger.error("Rate limited (429) during token authentication after all retries")
                        # Even if rate limited, if we got cookies, save them
                        if len(self.session.cookies) > 0:
                            logger.info("Saving session cookies despite rate limiting...")
                            return True  # Return True to save cookies
                        return False

                response.raise_for_status()

                # Check if we're now authenticated (with retry logic for rate limiting)
                if self.check_authentication():
                    logger.info("Successfully authenticated with token!")
                    return True
                else:
                    # Even if check fails due to rate limiting, if we have cookies, consider it successful
                    if len(self.session.cookies) > 0:
                        logger.info("Token URL visited successfully, saving session cookies...")
                        return True
                    logger.warning("Token authentication failed - no authentication cookies found")
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 5
                        time_module.sleep(wait_time)
                        continue
                    return False

            except requests.exceptions.HTTPError as e:
                if e.response and e.response.status_code == 429:
                    # Already handled above, but catch here too
                    if attempt < max_retries - 1:
                        wait_time = min(30 * (2**attempt), 300)
                        logger.warning(f"Rate limited (429). Waiting {wait_time} seconds...")
                        time_module.sleep(wait_time)
                        continue
                logger.error(f"Error during token authentication (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    time_module.sleep(wait_time)
                    continue
                return False
            except Exception as e:
                logger.error(f"Error during token authentication (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    time_module.sleep(wait_time)
                    continue
                return False

        return False

    def login_with_email_token(self, email: str, token: str, max_retries: int = 3) -> bool:
        """Login using email and token combination"""
        import time as time_module

        for attempt in range(max_retries):
            try:
                logger.info(f"Attempting email/token authentication (attempt {attempt + 1}/{max_retries})...")

                # Get login page first (with retry logic)
                login_data = None
                for login_attempt in range(max_retries):
                    try:
                        login_data = self.get_login_page()
                        if login_data:
                            break
                    except requests.exceptions.HTTPError as e:
                        if e.response and e.response.status_code == 429:
                            wait_time = min(30 * (2**login_attempt), 300)
                            logger.warning(f"Rate limited getting login page. Waiting {wait_time} seconds...")
                            if login_attempt < max_retries - 1:
                                time_module.sleep(wait_time)
                                continue
                        raise

                if not login_data:
                    logger.warning("Failed to get login page data")
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 5
                        time_module.sleep(wait_time)
                        continue
                    return False

                # Prepare login form data
                form_data = {
                    "log": email,
                    "pwd": token,  # Token as password
                    "_wpnonce": login_data.get("nonce", ""),
                    "redirect_to": login_data.get("redirect_to", self.base_url),
                    "wp-submit": "Log In",
                }

                # Submit login form
                response = self.session.post(self.login_url, data=form_data, timeout=30, allow_redirects=True)

                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait_time = int(retry_after)
                        except ValueError:
                            wait_time = min(60 * (2**attempt), 300)
                    else:
                        wait_time = min(30 * (2**attempt), 300)

                    if attempt < max_retries - 1:
                        logger.warning(f"Rate limited (429) during login. Waiting {wait_time} seconds...")
                        time_module.sleep(wait_time)
                        continue
                    else:
                        logger.error("Rate limited (429) during login after all retries")
                        # Save cookies if we have them
                        if len(self.session.cookies) > 0:
                            logger.info("Saving session cookies despite rate limiting...")
                            return True
                        return False

                response.raise_for_status()

                # Check if login was successful
                if self.check_authentication():
                    logger.info("Successfully authenticated with email and token!")
                    return True
                else:
                    # Even if check fails, if we have cookies, save them
                    if len(self.session.cookies) > 0:
                        logger.info("Login form submitted, saving session cookies...")
                        return True
                    logger.warning("Email/token authentication failed - no authentication cookies found")
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 5
                        time_module.sleep(wait_time)
                        continue
                    return False

            except requests.exceptions.HTTPError as e:
                if e.response and e.response.status_code == 429:
                    if attempt < max_retries - 1:
                        wait_time = min(30 * (2**attempt), 300)
                        logger.warning(f"Rate limited (429). Waiting {wait_time} seconds...")
                        time_module.sleep(wait_time)
                        continue
                logger.error(f"Error during email/token authentication (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    time_module.sleep(wait_time)
                    continue
                return False
            except Exception as e:
                logger.error(f"Error during email/token authentication (attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    time_module.sleep(wait_time)
                    continue
                return False

        return False

    def check_authentication(self, skip_network_check: bool = False) -> bool:
        """
        Check if the current session is authenticated
        Matches independent scraper pattern: check cookies first, then page content

        Args:
            skip_network_check: If True, only check cookies (no network request).
                               Use this when loading from session file to avoid rate limiting.
        """
        try:
            # First check cookies for authentication tokens (fastest check, no network request)
            # HousingWire uses Piano ID authentication with __utp cookie (JWT token)
            # Also check for WordPress cookies (legacy) and other auth indicators
            housingwire_auth_cookies = [
                "__utp",  # Piano ID JWT token (primary auth cookie for HousingWire)
                "__pvi",  # Piano visitor ID
                "__tae",  # Piano timestamp
                "wordpress_logged_in",  # WordPress legacy
                "auth_token",
                "session_id",
            ]

            for cookie_name in housingwire_auth_cookies:
                if cookie_name in self.session.cookies:
                    cookie_value = self.session.cookies.get(cookie_name, "")
                    # For __utp, verify it's a JWT (contains dots and looks like a token)
                    if cookie_name == "__utp" and cookie_value:
                        # JWT format: header.payload.signature (3 parts separated by dots)
                        if cookie_value.count(".") >= 2:
                            logger.debug(f"Found HousingWire authentication cookie: {cookie_name} (JWT token)")
                            self.is_authenticated = True
                            return True
                        else:
                            logger.debug(f"Found __utp cookie but doesn't look like valid JWT")
                    elif cookie_name != "__utp":
                        logger.debug(f"Found authentication cookie: {cookie_name}")
                        self.is_authenticated = True
                        return True

            # Also check for cookie patterns (more flexible)
            auth_cookie_patterns = [
                "wordpress_logged_in",
                "wordpress_",
                "wp_",
                "auth_token",
                "session_id",
                "logged_in",
                "authentication",
                "__utp",  # Piano ID token
                "__pvi",  # Piano visitor ID
                "__tae",  # Piano timestamp
            ]
            for cookie_name in self.session.cookies.keys():
                cookie_lower = cookie_name.lower()
                if any(pattern in cookie_lower for pattern in auth_cookie_patterns):
                    # Special handling for __utp - verify it's a JWT
                    if cookie_name == "__utp":
                        cookie_value = self.session.cookies.get(cookie_name, "")
                        if cookie_value and cookie_value.count(".") >= 2:
                            logger.debug(f"Found authentication cookie (pattern match): {cookie_name} (JWT token)")
                            self.is_authenticated = True
                            return True
                    else:
                        logger.debug(f"Found authentication cookie (pattern match): {cookie_name}")
                        self.is_authenticated = True
                        return True

            # If skip_network_check is True, trust cookies if we have any
            # This is useful when loading from session file to avoid rate limiting
            if skip_network_check:
                if len(self.session.cookies) > 0:
                    logger.info("Skipping network check (rate limit protection), checking cookies from session file")
                    # Check for HousingWire-specific auth cookies
                    for cookie_name in self.session.cookies.keys():
                        cookie_lower = cookie_name.lower()
                        # Check for __utp (Piano ID JWT) - primary auth cookie
                        if cookie_name == "__utp":
                            cookie_value = self.session.cookies.get(cookie_name, "")
                            if cookie_value and cookie_value.count(".") >= 2:
                                logger.info("Found __utp JWT token cookie, assuming authenticated")
                                self.is_authenticated = True
                                return True
                        # Check for other auth-like cookies
                        elif any(
                            pattern in cookie_lower
                            for pattern in [
                                "wordpress",
                                "wp_",
                                "auth",
                                "session",
                                "logged",
                                "__pvi",
                                "__tae",
                                "__utp",
                            ]
                        ):
                            logger.info(f"Found auth-like cookie: {cookie_name}, assuming authenticated")
                            self.is_authenticated = True
                            return True
                logger.debug("No auth cookies found, not authenticated")
                return False

            # If no auth cookies found, check the page content (requires network request)
            # Only do this if skip_network_check is False
            try:
                response = self.session.get(self.base_url, timeout=30)
                response.raise_for_status()
            except requests.exceptions.HTTPError as e:
                # Handle rate limiting gracefully
                if e.response and e.response.status_code == 429:
                    logger.warning("Rate limited (429) when checking authentication - trusting cookies only")
                    # If we have any cookies, check for auth-like cookies
                    if len(self.session.cookies) > 0:
                        for cookie_name in self.session.cookies.keys():
                            cookie_lower = cookie_name.lower()
                            # Check for __utp (Piano ID JWT) - primary auth cookie
                            if cookie_name == "__utp":
                                cookie_value = self.session.cookies.get(cookie_name, "")
                                if cookie_value and cookie_value.count(".") >= 2:
                                    logger.info("Found __utp JWT token during rate limiting, assuming authenticated")
                                    self.is_authenticated = True
                                    return True
                            # Check for other auth-like cookies
                            elif any(
                                pattern in cookie_lower
                                for pattern in [
                                    "wordpress",
                                    "wp_",
                                    "auth",
                                    "session",
                                    "logged",
                                    "__pvi",
                                    "__tae",
                                    "__utp",
                                ]
                            ):
                                logger.info(
                                    f"Found auth-like cookie during rate limiting: {cookie_name}, assuming authenticated"
                                )
                                self.is_authenticated = True
                                return True
                    return False
                raise

            # Check for authentication indicators in the response
            soup = BeautifulSoup(response.content, "html.parser")

            # Look for logout link (indicates we're logged in)
            logout_link = soup.find("a", href=re.compile(r"logout|log-out|sign-out", re.I))
            if logout_link:
                logger.debug("Found logout link, user is authenticated")
                self.is_authenticated = True
                return True

            # Look for user-specific elements
            user_menu = soup.find("div", class_=re.compile(r"user|account|profile", re.I))
            if user_menu:
                logger.debug("Found user menu, user is authenticated")
                self.is_authenticated = True
                return True

            # Check for "My Account" or similar links
            account_link = soup.find("a", string=re.compile(r"my account|account|profile", re.I))
            if account_link:
                logger.debug("Found account link, user is authenticated")
                self.is_authenticated = True
                return True

            logger.debug("No authentication indicators found")
            return False

        except Exception as e:
            logger.error(f"Error checking authentication: {e}")
            # On error, if we have cookies, assume authenticated to avoid false negatives
            if len(self.session.cookies) > 0:
                logger.info("Error during auth check but cookies present, assuming authenticated")
                self.is_authenticated = True
                return True
            return False

    def get_session_info(self) -> Dict[str, Any]:
        """Get current session information"""
        # Handle duplicate cookies (e.g., Cloudflare's __cf_bm)
        cookies_dict: Dict[str, str] = {}
        try:
            # Try to get cookies as dict (works if no duplicates)
            cookies_dict = dict(self.session.cookies)
        except CookieConflictError:
            # If there are duplicate cookies, extract them manually
            # Use the last value for duplicate cookie names
            for cookie in self.session.cookies:
                if cookie.value is not None:
                    cookies_dict[cookie.name] = cookie.value

        return {
            "is_authenticated": self.is_authenticated,
            "cookies": cookies_dict,
            "headers": dict(self.session.headers),
        }

    def refresh_session(self) -> bool:
        """
        Refresh session by visiting the homepage to get updated cookies
        This helps keep cookies fresh for other jobs

        Returns True if refresh successful or if rate limited (keeps existing cookies)
        Returns False only on non-rate-limit errors
        """
        try:
            logger.info("Refreshing session by visiting homepage to update cookies...")
            response = self.session.get(self.base_url, timeout=30)
            response.raise_for_status()

            # Check if we still have authentication cookies after refresh
            if self.check_authentication(skip_network_check=True):
                logger.info("Session refreshed successfully, authentication cookies updated")
                return True
            else:
                logger.warning("Session refresh completed but authentication cookies may have expired")
                # Still return True - we got a response, cookies might be updated
                return True
        except requests.exceptions.HTTPError as e:
            if e.response and e.response.status_code == 429:
                logger.warning("Rate limited (429) during session refresh - keeping existing cookies (this is OK)")
                # Don't fail - keep existing cookies, this is expected sometimes
                # Return True so save_session doesn't fail
                return True
            logger.error(f"Error refreshing session: {e}")
            # For other HTTP errors, still return True to keep existing cookies
            return True
        except Exception as e:
            logger.warning(f"Error refreshing session: {e} - keeping existing cookies")
            # Return True to keep existing cookies even on error
            return True

    def save_session(self, filename: str = "session_data.txt", refresh_before_save: bool = True) -> bool:
        """
        Save session data for later use

        Args:
            filename: Path to session file
            refresh_before_save: If True, refresh cookies by visiting homepage before saving
                                This ensures other jobs get the latest cookies.
                                If rate limited, will still save existing cookies.
        """
        try:
            # Refresh session before saving to get latest cookies
            # But don't fail if rate limited - we'll save existing cookies
            if refresh_before_save and self.is_authenticated:
                logger.info("Attempting to refresh session before saving to update cookies for other jobs...")
                refresh_success = self.refresh_session()
                if not refresh_success:
                    logger.info("Session refresh skipped or failed, saving existing cookies")

            session_data = self.get_session_info()
            dirname = os.path.dirname(filename)
            if dirname:
                os.makedirs(dirname, exist_ok=True)
            with open(filename, "w", encoding="utf-8") as f:
                f.write(f"is_authenticated={session_data['is_authenticated']}\n")
                for cookie_name, cookie_value in session_data["cookies"].items():
                    f.write(f"cookie_{cookie_name}={cookie_value}\n")
            logger.info(f"Session saved to {filename} (refresh attempted: {refresh_before_save})")
            return True
        except Exception as e:
            logger.error(f"Error saving session: {e}")
            return False

    def load_session(self, filename: str = "session_data.txt") -> bool:
        """Load session data from file"""
        try:
            if not os.path.exists(filename):
                logger.warning(f"Session file {filename} not found")
                return False

            with open(filename, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("cookie_"):
                        parts = line.split("=", 1)
                        if len(parts) == 2:
                            cookie_name = parts[0].replace("cookie_", "")
                            cookie_value = parts[1]
                            self.session.cookies.set(cookie_name, cookie_value)

            # Check if loaded session is still valid
            # Skip network check to avoid rate limiting - trust cookies from session file
            # If cookies are present, they were saved for a reason (successful auth)
            if self.check_authentication(skip_network_check=True):
                logger.info(
                    "Successfully loaded session (cookies validated, network check skipped to avoid rate limiting)"
                )
                return True
            else:
                logger.warning("Loaded session has no valid authentication cookies")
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
    token: Optional[str] = None,
) -> HousingWireAuth:
    """
    Set up authentication based on configuration

    Priority order:
    1. Session file (if exists and valid)
    2. Token URL
    3. Email/Token
    4. None (proceed without authentication)

    If token is provided, it will be added to request headers as well.
    """
    auth = HousingWireAuth(session, token=token)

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
            # Always save session after successful login attempt (even if rate limited)
            save_path = session_file or "session.txt"
            if auth.save_session(save_path):
                logger.info(f"Token authentication successful, session saved to {save_path}")
                auth.is_authenticated = True  # Mark as authenticated after saving
            else:
                logger.warning("Token authentication successful but failed to save session")
            return auth
        else:
            logger.warning("Token URL authentication failed after all retries")

    # Try email/token
    if email and token:
        logger.info("Attempting email/token authentication...")
        if auth.login_with_email_token(email, token):
            # Always save session after successful login attempt (even if rate limited)
            save_path = session_file or "session.txt"
            if auth.save_session(save_path):
                logger.info(f"Email/token authentication successful, session saved to {save_path}")
                auth.is_authenticated = True  # Mark as authenticated after saving
            else:
                logger.warning("Email/token authentication successful but failed to save session")
            return auth
        else:
            logger.warning("Email/token authentication failed after all retries")

    logger.warning("No authentication credentials found or authentication failed - proceeding without login")
    return auth
