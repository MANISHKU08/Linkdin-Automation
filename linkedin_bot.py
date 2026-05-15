import random
import time
import json
import os
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
from webdriver_manager.chrome import ChromeDriverManager
from logger import logger_instance as logger

class LinkedInBot:
    """
    Advanced LinkedIn Automation Engine.
    Handles authentication, searching, and connection requests with anti-detection features.
    """
    def __init__(self, config_path="config.json", status_callback=None):
        self.config = self._load_config(config_path)
        self.status_callback = status_callback
        self.driver = None
        self.is_running = False
        self.requests_sent_today = 0
        self.max_requests = self.config.get("max_requests_per_day", 25)
        self.cookies_path = "linkedin_cookies.json"

    def _load_config(self, path):
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}

    def _update_status(self, message):
        logger.info(message)
        if self.status_callback:
            self.status_callback(message)

    def init_driver(self):
        """Initializes Chrome with anti-detection settings."""
        try:
            self._update_status("Initializing secure browser environment...")
            chrome_options = Options()
            
            # Anti-detection flags
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            if self.config.get("headless", False):
                chrome_options.add_argument("--headless")
            
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            
            # User Agent to look more human
            chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36")

            # Try to initialize driver (Selenium 4.6+ has built-in Selenium Manager)
            try:
                # First try native Selenium Manager (often bypasses webdriver_manager connection issues)
                self.driver = webdriver.Chrome(options=chrome_options)
            except Exception as e:
                logger.warning(f"Native Selenium Manager failed ({e}), trying webdriver_manager fallback...")
                try:
                    # Fallback to webdriver_manager if native fails
                    service = Service(ChromeDriverManager().install())
                    self.driver = webdriver.Chrome(service=service, options=chrome_options)
                except Exception as wdm_e:
                    # If webdriver_manager also fails (e.g. rate limit / offline API check), try using local path if possible
                    logger.error(f"webdriver_manager failed: {wdm_e}")
                    raise Exception("Could not initialize Chrome Driver. Please check internet connection or Chrome installation.")
            
            # Remove webdriver flag via CDP
            self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
                "source": """
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    })
                """
            })
            
            return True
        except Exception as e:
            self._update_status(f"CRITICAL: Driver initialization failed: {e}")
            logger.exception(e)
            return False

    def login(self, email, password):
        """Authenticates with LinkedIn. Simple and direct."""
        try:
            self._update_status("Navigating to login page...")
            self.driver.get("https://www.linkedin.com/login")
            time.sleep(3)  # Let the page fully render
            
            # Handle cookie consent banners if they appear
            try:
                cookie_btn = self.driver.find_elements(By.XPATH, "//button[contains(text(), 'Accept')] | //button[contains(text(), 'Agree')]")
                if cookie_btn:
                    cookie_btn[0].click()
                    time.sleep(1)
            except:
                pass

            # Wait for the page to settle and find login fields
            self._update_status("Looking for login fields...")
            email_field = None
            pass_field = None
            
            # Try for up to 15 seconds with multiple strategies
            for attempt in range(15):
                # Strategy 1: Standard IDs
                fields = self.driver.find_elements(By.ID, "username")
                if fields:
                    email_field = fields[0]
                    pass_fields = self.driver.find_elements(By.ID, "password")
                    if pass_fields:
                        pass_field = pass_fields[0]
                        break
                
                # Strategy 2: Name attributes
                fields = self.driver.find_elements(By.NAME, "session_key")
                if fields:
                    email_field = fields[0]
                    pass_fields = self.driver.find_elements(By.NAME, "session_password")
                    if pass_fields:
                        pass_field = pass_fields[0]
                        break
                
                # Strategy 3: Any visible input fields
                all_inputs = self.driver.find_elements(By.TAG_NAME, "input")
                visible_inputs = []
                for inp in all_inputs:
                    try:
                        if inp.is_displayed():
                            inp_type = inp.get_attribute("type") or ""
                            if inp_type in ["text", "email", "password", ""]:
                                visible_inputs.append(inp)
                    except:
                        continue
                
                if len(visible_inputs) >= 2:
                    email_field = visible_inputs[0]
                    for inp in visible_inputs:
                        if inp.get_attribute("type") == "password":
                            pass_field = inp
                            break
                    if pass_field:
                        break
                
                time.sleep(1)
            
            if not email_field or not pass_field:
                self._update_status("Could not find login fields after 15 seconds.")
                # Log the page source for debugging
                logger.error(f"Page URL: {self.driver.current_url}")
                logger.error(f"Page title: {self.driver.title}")
                return False
            
            self._update_status("Found login fields. Entering credentials...")
            time.sleep(random.uniform(1, 2))
            
            # Clear and type email
            email_field.click()
            email_field.clear()
            email_field.send_keys(email)
            time.sleep(random.uniform(0.5, 1.5))
            
            # Clear and type password
            pass_field.click()
            pass_field.clear()
            pass_field.send_keys(password)
            time.sleep(random.uniform(0.5, 1))
            
            # Find and click the LINKEDIN sign in button (NOT Apple/Google/Microsoft)
            login_btn = None
            # Skip social login buttons that contain these words
            social_keywords = ["apple", "google", "microsoft", "iphone", "continue with", "sign in with"]
            
            # First try: find button with type="submit" and text "Sign in" (exact LinkedIn button)
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            for btn in buttons:
                try:
                    btn_type = btn.get_attribute("type") or ""
                    btn_text = (btn.text or "").strip().lower()
                    btn_aria = (btn.get_attribute("aria-label") or "").lower()
                    
                    # Skip social login buttons
                    full_text = btn_text + " " + btn_aria
                    if any(kw in full_text for kw in social_keywords):
                        continue
                    
                    # Match the actual LinkedIn Sign In button
                    if btn_type == "submit" and ("sign in" in btn_text or "log in" in btn_text or btn_text == ""):
                        login_btn = btn
                        break
                except:
                    continue
            
            # Fallback: use keyboard Enter to submit the form
            if not login_btn:
                self._update_status("Sign In button not found, pressing Enter to submit...")
                pass_field.send_keys(Keys.RETURN)
            else:
                self._update_status("Clicking Sign In...")
                login_btn.click()
            
            # Wait for page to change (up to 30 seconds)
            self._update_status("Waiting for login to complete...")
            for i in range(30):
                time.sleep(1)
                current_url = self.driver.current_url or ""
                if "feed" in current_url or "mynetwork" in current_url:
                    self._update_status("Login successful! Reached feed.")
                    self.save_cookies()
                    return True
                if "checkpoint" in current_url or "challenge" in current_url:
                    self._update_status("SECURITY CHECK detected! Please solve it manually in the browser...")
                    # Wait up to 120 seconds for user to solve CAPTCHA
                    for j in range(120):
                        time.sleep(1)
                        current_url = self.driver.current_url or ""
                        if "feed" in current_url or "mynetwork" in current_url:
                            self._update_status("Security check passed. Login successful!")
                            self.save_cookies()
                            return True
                    self._update_status("Timed out waiting for security check.")
                    return False
            
            # Final check - maybe we're logged in but on a different page
            current_url = self.driver.current_url or ""
            if "login" not in current_url:
                self._update_status(f"Login appears successful. URL: {current_url}")
                self.save_cookies()
                return True
            
            self._update_status("Login failed. Still on login page after 30 seconds.")
            return False
                
        except Exception as e:
            self._update_status(f"Login error: {str(e)}")
            logger.error(f"Login error: {e}", exc_info=True)
            return False

    def save_cookies(self):
        """Saves current browser cookies to a file."""
        try:
            with open(self.cookies_path, 'w') as f:
                json.dump(self.driver.get_cookies(), f)
            logger.info("Session cookies saved.")
        except Exception as e:
            logger.error(f"Failed to save cookies: {e}")

    def load_cookies(self):
        """Loads saved cookies into the browser."""
        try:
            if os.path.exists(self.cookies_path):
                self.driver.get("https://www.linkedin.com") # Must be on domain
                with open(self.cookies_path, 'r') as f:
                    cookies = json.load(f)
                    for cookie in cookies:
                        try:
                            self.driver.add_cookie(cookie)
                        except:
                            continue
                self.driver.refresh()
                time.sleep(3)
                logger.info("Session cookies loaded.")
                return True
        except Exception as e:
            logger.error(f"Failed to load cookies: {e}")
        return False

    def is_logged_in(self):
        """Checks if current page shows we are logged in. Does NOT navigate."""
        try:
            current_url = self.driver.current_url or ""
            if "feed" in current_url or "mynetwork" in current_url:
                return True
            # Check for nav bar
            nav = self.driver.find_elements(By.ID, "global-nav")
            if nav:
                return True
            return False
        except:
            return False

    def login_flow(self, email, password):
        """Smart login flow: Try cookies first, then credentials."""
        # Try loading cookies
        if self.load_cookies():
            if self.is_logged_in():
                self._update_status("Resumed session via cookies.")
                return True
            else:
                self._update_status("Cookies expired. Logging in fresh...")
        
        return self.login(email, password)

    def simulate_human_behavior(self, min_wait=None, max_wait=None):
        """Randomized delays to mimic human interaction."""
        low = min_wait or self.config.get("random_delay_min", 2)
        high = max_wait or self.config.get("random_delay_max", 6)
        sleep_time = random.uniform(low, high)
        time.sleep(sleep_time)

    def random_scroll(self):
        """Scrolls the page to trigger lazy loading and mimic reading."""
        scroll_height = self.driver.execute_script("return document.body.scrollHeight")
        current_scroll = 0
        while current_scroll < scroll_height:
            step = random.randint(300, 600)
            current_scroll += step
            self.driver.execute_script(f"window.scrollTo(0, {current_scroll});")
            time.sleep(random.uniform(0.5, 1.5))
            if random.random() > 0.8: break # Occasionally stop scrolling early

    def run_automation(self, keyword, max_requests, message=None):
        """Main automation loop."""
        self.is_running = True
        self.requests_sent_today = 0
        
        try:
            for page in range(1, 6): # Pagination up to 5 pages
                if not self.is_running or self.requests_sent_today >= max_requests:
                    break
                    
                search_url = f"https://www.linkedin.com/search/results/people/?keywords={keyword}&page={page}"
                
                # Retry loop for getting the search URL to handle transient network errors (e.g., ERR_NAME_NOT_RESOLVED)
                success = False
                for attempt in range(3):
                    try:
                        self.driver.get(search_url)
                        success = True
                        break
                    except Exception as e:
                        self._update_status(f"Network error on page load (attempt {attempt+1}/3)... retrying.")
                        time.sleep(3)
                
                if not success:
                    self._update_status(f"Failed to load search page {page} after 3 attempts.")
                    break
                
                self._update_status(f"Searching page {page} for '{keyword}'...")
                
                # Wait for search results to load
                time.sleep(5)
                
                # Scroll down to load all results
                for scroll in range(3):
                    self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(2)
                self.driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(1)
                
                # === FIND CONNECT BUTTONS ===
                connect_buttons = []
                
                # Broadest possible search: any clickable element containing 'Connect' or invite aria-labels
                xpath_query = (
                    "//button[contains(., 'Connect') or contains(@aria-label, 'connect') or contains(@aria-label, 'Invite')] | "
                    "//a[contains(., 'Connect') or contains(@aria-label, 'connect')] | "
                    "//*[@role='button' and (contains(., 'Connect') or contains(@aria-label, 'connect'))]"
                )
                all_connect_btns = self.driver.find_elements(By.XPATH, xpath_query)
                
                # Filter: only keep elements that actually represent a connection request
                valid_buttons = []
                for b in all_connect_btns:
                    try:
                        btn_text = (b.text or "").strip()
                        btn_aria = (b.get_attribute("aria-label") or "").strip()
                        full_text = btn_text + " " + btn_aria
                        
                        # Exclude massive container elements by checking text length
                        if len(full_text) > 150:
                            continue
                            
                        # Must contain Connect/connect/invite but NOT Pending/Withdraw
                        if ("connect" in full_text.lower() or "invite" in full_text.lower()) and "pending" not in full_text.lower() and "withdraw" not in full_text.lower():
                            if b not in valid_buttons:
                                # is_enabled() might fail on non-button elements, so we check it safely
                                is_clickable = True
                                try:
                                    if not b.is_enabled():
                                        is_clickable = False
                                except:
                                    pass
                                
                                if is_clickable:
                                    valid_buttons.append(b)
                    except:
                        continue
                
                self._update_status(f"Page {page}: Found {len(valid_buttons)} Connect buttons.")
                
                if len(valid_buttons) == 0:
                    # Debug: log what buttons ARE on the page
                    all_btns = self.driver.find_elements(By.TAG_NAME, "button")
                    btn_labels = []
                    for ab in all_btns[:20]:
                        try:
                            label = ab.get_attribute("aria-label") or ab.text or "(no label)"
                            btn_labels.append(label[:50])
                        except:
                            continue
                    logger.info(f"DEBUG - First 20 button labels on page: {btn_labels}")
                    self._update_status(f"Page {page}: No Connect buttons found. Trying next page...")
                    continue
                
                for btn in valid_buttons:
                    if not self.is_running or self.requests_sent_today >= max_requests:
                        break
                        
                    try:
                        # Get the name from aria-label for logging
                        aria = btn.get_attribute("aria-label") or "someone"
                        self._update_status(f"Attempting to connect: {aria}")
                        
                        # Scroll to button
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", btn)
                        time.sleep(random.uniform(1, 2))
                        
                        # Click Connect using ActionChains (more reliable for React applications)
                        try:
                            # Standard click
                            btn.click()
                        except:
                            try:
                                # ActionChains click (simulates real mouse)
                                from selenium.webdriver.common.action_chains import ActionChains
                                ActionChains(self.driver).move_to_element(btn).click().perform()
                            except:
                                # Fallback to JS click
                                self.driver.execute_script("arguments[0].click();", btn)
                        
                        # Wait for modal to render
                        time.sleep(random.uniform(3, 5))
                        
                        # Handle the connection modal
                        if not self._handle_connection_modal(message):
                            # Try dismissing any popup and continue
                            self._dismiss_modal()
                            continue
                        
                    except StaleElementReferenceException:
                        continue
                    except Exception as e:
                        logger.warning(f"Failed to interact with a connect button: {e}")
                        self._dismiss_modal()
                        continue
                        
            self._update_status(f"Automation complete. Total requests sent: {self.requests_sent_today}")
            
        except Exception as e:
            self._update_status(f"Automation error: {e}")
            logger.exception(e)
        finally:
            self.is_running = False

    def _dismiss_modal(self):
        """Dismiss any open modal/dialog."""
        try:
            dismiss = self.driver.find_elements(By.XPATH, "//button[@aria-label='Dismiss' or @aria-label='Close']")
            if dismiss:
                dismiss[0].click()
                time.sleep(1)
        except:
            pass

    def _handle_connection_modal(self, custom_note):
        """Handles the modal that appears after clicking Connect. Returns True if request was sent."""
        try:
            time.sleep(2)
            
            if custom_note:
                # Try to click "Add a note"
                add_note_btns = self.driver.find_elements(By.XPATH, 
                    "//*[self::button or @role='button'][contains(., 'Add a note') or contains(@aria-label, 'Add a note')]"
                )
                if add_note_btns:
                    add_note_btns[0].click()
                    time.sleep(1)
                    
                    # Find the note textarea
                    note_area = None
                    for selector in ["#custom-message", "textarea[name='message']", "textarea"]:
                        areas = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if areas:
                            note_area = areas[0]
                            break
                    
                    if note_area:
                        note_area.send_keys(custom_note)
                        time.sleep(1)
                    
                    # Click Send
                    send_btns = self.driver.find_elements(By.XPATH, 
                        "//*[self::button or @role='button'][contains(., 'Send') or contains(@aria-label, 'Send')]"
                    )
                    
                    # Filter out the 'Send without a note' button just in case
                    send_btns = [b for b in send_btns if "without" not in (b.text or "").lower()]
                    
                    if send_btns:
                        send_btns[0].click()
                        self.requests_sent_today += 1
                        self._update_status(f"✅ SUCCESS ({self.requests_sent_today}/{self.max_requests}): Connection request sent WITH note!")
                        time.sleep(random.uniform(3, 6))
                        return True
            else:
                # Send WITHOUT a note - look for the button
                send_btns = self.driver.find_elements(By.XPATH, 
                    "//*[self::button or @role='button'][contains(., 'Send without a note') or contains(., 'Send now') or contains(@aria-label, 'Send without a note')]"
                )
                if send_btns:
                    try:
                        send_btns[0].click()
                    except:
                        self.driver.execute_script("arguments[0].click();", send_btns[0])
                        
                    self.requests_sent_today += 1
                    self._update_status(f"✅ SUCCESS ({self.requests_sent_today}/{self.max_requests}): Connection request sent!")
                    time.sleep(random.uniform(3, 6))
                    return True
                
                # Maybe LinkedIn sent it directly without a modal (happens sometimes)
                # Check if the button changed to "Pending"
                time.sleep(1)
                pending = self.driver.find_elements(By.XPATH, "//*[contains(., 'Pending')]")
                if pending:
                    self.requests_sent_today += 1
                    self._update_status(f"✅ SUCCESS ({self.requests_sent_today}/{self.max_requests}): Connection sent (auto-accepted)!")
                    time.sleep(random.uniform(3, 6))
                    return True
            
            self._update_status("Connection modal not found or already sent.")
            return False
            
        except Exception as e:
            logger.error(f"Error handling connection modal: {e}")
            return False

    def stop(self):
        self.is_running = False
        self._update_status("Stop signal received. Cleaning up...")

    def close(self):
        if self.driver:
            self.driver.quit()
            self._update_status("Browser closed.")
