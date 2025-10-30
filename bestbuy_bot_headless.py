import os
import time
import logging
import sys

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)

# -----------------------------------------------------------------------------
# Logging Configuration
# -----------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# -----------------------------------------------------------------------------
# CONSTANTS / SETTINGS
# -----------------------------------------------------------------------------
CHROME_BINARY_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"  # Adjust if needed

# Path to the User Data directory
USER_DATA_DIR = r"C:\Users\daniel\AppData\Local\Google\Chrome\User Data"  # Adjust based on your OS and username

# Profile directory name (e.g., "Profile 1" for the second profile)
PROFILE_DIRECTORY = "SeleniumProfile"  # Replace with your actual profile folder name

# 5090 URL
BESTBUY_URL = "https://www.bestbuy.com/site/sku/6614151.p?skuId=6614151"

# Test URL
# BESTBUY_URL = "https://www.bestbuy.com"

# Securely retrieve CVV from environment variable; fallback to "932"
CVV_CODE = os.environ.get("BESTBUY_CVV", "932")

# Intervals (seconds)
CHECK_INTERVAL = 15
SOLD_OUT_REFRESH_INTERVAL = 5

def setup_driver():
    """
    Create a headless undetected_chromedriver instance using a dedicated Chrome profile with optimized settings.
    """
    options = uc.ChromeOptions()
    options.binary_location = CHROME_BINARY_PATH

    # Headless mode options
    options.add_argument("--headless=new")  # Use the new headless mode
    # options.add_argument("--headless")     # Fallback to traditional headless mode if needed

    # Use the dedicated Chrome profile
    options.add_argument(f"--user-data-dir={USER_DATA_DIR}")
    options.add_argument(f"--profile-directory={PROFILE_DIRECTORY}")

    # Window size for consistent rendering
    options.add_argument("--window-size=1920,1080")

    # Disable extensions and infobars
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")

    # Disable notifications and popups
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-popup-blocking")

    # Performance optimizations
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-software-rasterizer")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--mute-audio")
    options.add_argument("--log-level=3")  # Suppress logging

    # Custom user agent to mimic a real browser
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/110.0.0.0 Safari/537.36"
    )

    # Optimize resource loading
    prefs = {
        "profile.default_content_setting_values": {
            "images": 2,          # Disable images
            "javascript": 1,      # Enable JavaScript
            "stylesheet": 1,      # Enable CSS
            "font": 1,            # Enable fonts
            "cookies": 1,         # Enable cookies
            "popups": 2,          # Disable popups
            "geolocation": 2,     # Disable geolocation
            "notifications": 2,   # Disable notifications
            "auto_select_certificate": 2,
            "fullscreen": 2,
            "mouselock": 2,
            "mixed_script": 2,
            "media_stream": 2,
            "media_stream_mic": 2,
            "media_stream_camera": 2,
            "protocol_handlers": 2,
            "ppapi_broker": 2,
            "automatic_downloads": 2,
            "midi_sysex": 2,
            "push_messaging": 2,
            "ssl_cert_decisions": 2,
            "metro_switch_to_desktop": 2,
            "protected_media_identifier": 2,
            "app_banner": 2,
            "site_engagement": 2,
            "durable_storage": 2,
        }
    }
    options.add_experimental_option("prefs", prefs)

    # Suppress background networking
    options.add_argument("--disable-background-networking")

    # Set page load strategy to 'eager' to proceed once DOM is ready
    caps = DesiredCapabilities.CHROME.copy()
    caps["pageLoadStrategy"] = "eager"  # Options: "none", "eager", "normal"
    # caps['goog:loggingPrefs'] = {'performance': 'ALL'}  # Removed to prevent errors

    driver = uc.Chrome(
        options=options,
        desired_capabilities=caps,
        use_subprocess=True,  # Toggle between True and False based on testing
    )
    logging.info("Headless UC driver created with dedicated profile and streamlined optimizations.")
    return driver

def take_screenshot(driver, filename: str, condition=True):
    """
    Helper function to capture a screenshot with the given filename.
    Capture only if 'condition' is True.
    """
    if condition:
        try:
            driver.save_screenshot(filename)
            logging.info(f"Screenshot saved: {filename}")
        except Exception as e:
            logging.error(f"Could not save screenshot '{filename}': {e}")

def check_stock_status(driver):
    """
    Navigate to BESTBUY_URL and check if we see an in-stock 'Add to Cart' button
    or a 'Sold Out' button.

    Returns:
      - "in_stock" if we see 'Add to Cart'.
      - "sold_out" if we see 'Sold Out'.
      - "oos" if neither applies or we timed out.
    """
    try:
        logging.info("Navigating to product page...")
        start_time = time.time()
        driver.get(BESTBUY_URL)
        navigation_time = time.time() - start_time
        logging.info(f"Navigation to product page took {navigation_time:.2f} seconds.")

        # Take a screenshot immediately after navigation
        take_screenshot(driver, "1_product_page.png")

        wait = WebDriverWait(driver, 15)
        atc_button = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "button.add-to-cart-button"))
        )

        button_text = atc_button.text.strip().lower()
        logging.info(f"Found button. Text is: '{button_text}'")

        # Take a screenshot right after the button is found
        if "add to cart" in button_text:
            take_screenshot(driver, "2_in_stock.png")
            logging.info("[IN STOCK] Found 'Add to Cart' button.")
            return "in_stock"
        elif "sold out" in button_text:
            take_screenshot(driver, "2_sold_out.png")
            logging.info("[OUT OF STOCK] Found 'Sold Out' button.")
            return "sold_out"
        else:
            take_screenshot(driver, "2_out_of_stock_other.png")
            logging.info("[OUT OF STOCK] Button is neither 'Add to Cart' nor 'Sold Out'.")
            return "oos"

    except TimeoutException:
        logging.info("[OUT OF STOCK] Timed out waiting for the Add to Cart button.")
        take_screenshot(driver, "2_timeout_waiting_for_button.png")
        return "oos"
    except Exception as e:
        logging.error(f"Unexpected issue in check_stock_status: {e}")
        take_screenshot(driver, "2_unexpected_error.png")
        return "oos"

def add_to_cart(driver):
    """
    Click the 'Add to Cart' button, then WAIT on the same page for confirmation
    that the item was added. Instead of refreshing if it doesn't appear quickly,
    we'll do a longer wait.

    Returns True if successfully confirmed, False otherwise.
    """
    try:
        add_btn = driver.find_element(By.CSS_SELECTOR, "button.add-to-cart-button")
        driver.execute_script("arguments[0].click();", add_btn)
        logging.info("Clicked 'Add to Cart' button.")

        wait = WebDriverWait(driver, 30)  
        confirmation_btn = wait.until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "a.c-button-link.go-to-cart, a[data-test-id='go-to-cart']")
            )
        )
        logging.info("[SUCCESS] Item was presumably added to cart (modal/link found).")
        take_screenshot(driver, "3_added_to_cart.png")
        return True

    except NoSuchElementException:
        logging.error("Could not find 'Add to Cart' button.")
        take_screenshot(driver, "3_no_add_button.png")
        return False
    except TimeoutException:
        logging.error("Timed out waiting for 'Go to Cart' confirmation link (30s).")
        take_screenshot(driver, "3_timeout_atc_confirmation.png")
        return False
    except Exception as e:
        logging.error(f"Unexpected error while adding to cart: {e}")
        take_screenshot(driver, "3_unexpected_error.png")
        return False

def proceed_to_checkout(driver):
    """
    Go directly to the cart page, then click 'Checkout' if available.
    """
    try:
        driver.get("https://www.bestbuy.com/cart")
        logging.info("[ACTION] Navigated to the cart page.")
        take_screenshot(driver, "4_cart_page.png")

        wait = WebDriverWait(driver, 10)
        checkout_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//button[@data-track='Checkout - Top']"))
        )
        driver.execute_script("arguments[0].click();", checkout_btn)
        logging.info("[ACTION] Clicked 'Checkout' button.")

        # Wait until the CVV field is visible (confirm checkout page loaded)
        wait.until(EC.visibility_of_element_located((By.ID, "credit-card-cvv")))
        logging.info("[SUCCESS] Checkout page loaded successfully.")
        take_screenshot(driver, "5_checkout_page_loaded.png")

    except TimeoutException:
        logging.error("[ERROR] Timed out finding 'Checkout' button or CVV field.")
        take_screenshot(driver, "5_timeout_checkout_page.png")
    except Exception as e:
        logging.error(f"[ERROR] Unexpected issue in proceed_to_checkout: {e}")
        take_screenshot(driver, "5_unexpected_error.png")

def switch_to_shipping(driver):
    """
    Click the 'Switch to shipping' button if present.
    """
    try:
        wait = WebDriverWait(driver, 5)
        switch_button = wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(., 'Switch to shipping')]")
            )
        )
        button_text = switch_button.text.strip().lower()
        logging.info(f"Found button with text: '{button_text}'")

        if "switch to shipping" in button_text:
            driver.execute_script("arguments[0].click();", switch_button)
            logging.info("[ACTION] Clicked 'Switch to shipping' button.")
            take_screenshot(driver, "6_switch_to_shipping.png")
        else:
            logging.warning("[WARNING] Button text doesn't match 'Switch to shipping'.")

    except TimeoutException:
        logging.info("[INFO] 'Switch to shipping' button not found. Skipping...")
    except Exception as e:
        logging.error(f"[ERROR] Unexpected issue while switching fulfillment method: {e}")
        take_screenshot(driver, "6_unexpected_error_switch_shipping.png")

def input_cvv(driver):
    """
    Input the CVV code into the relevant field on the payment screen.
    """
    try:
        wait = WebDriverWait(driver, 5)
        cvv_field = wait.until(EC.visibility_of_element_located((By.ID, "cvv")))
        cvv_field.clear()
        cvv_field.send_keys(CVV_CODE)
        logging.info(f"[ACTION] Entered CVV code: {CVV_CODE}")
        take_screenshot(driver, "7_entered_cvv.png")

    except TimeoutException:
        logging.error("[ERROR] Timed out waiting for CVV field.")
        take_screenshot(driver, "7_timeout_cvv_field.png")
    except Exception as e:
        logging.error(f"[ERROR] Unexpected error in input_cvv: {e}")
        take_screenshot(driver, "7_unexpected_error_cvv.png")

def place_order(driver):
    """
    Click the final 'Place Your Order' button, then optionally verify confirmation.
    """
    try:
        wait = WebDriverWait(driver, 10)
        place_order_btn = wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[@data-track='Place your Order - In-line']")
            )
        )
        driver.execute_script("arguments[0].click();", place_order_btn)
        logging.info("[ACTION] Clicked 'Place Your Order' button.")

        # Wait for an order confirmation indicator. Adjust selector if needed.
        wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".order-confirmation"))
        )
        logging.info("[SUCCESS] Order placed (confirmation found).")
        take_screenshot(driver, "8_order_placed.png")

    except TimeoutException:
        logging.error("[ERROR] Timed out waiting for order confirmation.")
        take_screenshot(driver, "8_timeout_order_confirmation.png")
    except Exception as e:
        logging.error(f"[ERROR] Error in place_order: {e}")
        take_screenshot(driver, "8_unexpected_error_order.png")

def check_and_purchase(driver):
    """
    - Check stock status
    - If in_stock -> add to cart, proceed to checkout, etc.
    - If sold_out -> shorter refresh
    - If out of stock -> normal refresh
    """
    status = check_stock_status(driver)

    if status == "in_stock":
        was_added = add_to_cart(driver)
        if was_added:
            proceed_to_checkout(driver)
            switch_to_shipping(driver)
            input_cvv(driver)
            place_order(driver)

            logging.info("[INFO] Waiting 30 seconds post-order before next action.")
            time.sleep(30)
        else:
            logging.info("[INFO] Could not confirm item added to cart. Will retry later.")
        return CHECK_INTERVAL

    elif status == "sold_out":
        # Return the shorter "sold out" interval
        return SOLD_OUT_REFRESH_INTERVAL

    else:  # status == "oos"
        return CHECK_INTERVAL

def test_driver_navigation(driver):
    """
    Perform an initial test to ensure the driver is set up correctly.
    """
    try:
        test_url = "https://www.google.com"
        start_time = time.time()
        driver.get(test_url)
        navigation_time = time.time() - start_time
        logging.info(f"Successfully navigated to {test_url} in {navigation_time:.2f} seconds.")
        take_screenshot(driver, "test_navigation.png")
    except Exception as e:
        logging.error(f"Navigation test failed: {e}")
        take_screenshot(driver, "test_navigation_error.png")

def main():
    driver = setup_driver()
    logging.info("Starting Best Buy stock checker with headless UC and dedicated profile...")

    try:
        test_driver_navigation(driver)  # Run navigation test
        while True:
            sleep_time = check_and_purchase(driver)
            logging.info(f"Will check again in {sleep_time} seconds...\n")
            time.sleep(sleep_time)
    except KeyboardInterrupt:
        logging.warning("[!] User interrupted. Exiting...")
    except Exception as e:
        logging.error(f"[ERROR] Unexpected main() error: {e}")
        take_screenshot(driver, "main_unexpected_error.png")
    finally:
        driver.quit()
        logging.info("Driver quit. Program finished.")

if __name__ == "__main__":
    main()
