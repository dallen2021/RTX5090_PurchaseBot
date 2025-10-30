import os
import time
import random
import logging
import sys

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import undetected_chromedriver as uc
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    ElementNotInteractableException,
    StaleElementReferenceException,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

CHROME_BINARY_PATH = r"C:\Users\daniel\Desktop\chrome-win64\chrome-win64\chrome.exe"
USER_DATA_DIR = r"C:\Users\daniel\AppData\Local\Google\Chrome\User Data"
PROFILE_DIRECTORY = "SeleniumProfile"
BESTBUY_URL = "https://www.bestbuy.com/site/sku/6614151.p?skuId=6614151"

# Securely retrieve CVV from environment variable; fallback to "932"
CVV_CODE = os.environ.get("BESTBUY_CVV", "932")

# Use ranges to randomize intervals
CHECK_INTERVAL = (10, 15)
SOLD_OUT_REFRESH_INTERVAL = (3, 7)

def random_interval(interval_range):
    return random.randint(*interval_range)

def setup_driver():
    options = uc.ChromeOptions()
    options.binary_location = CHROME_BINARY_PATH
    options.add_argument(f"--user-data-dir={USER_DATA_DIR}")
    options.add_argument(f"--profile-directory={PROFILE_DIRECTORY}")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--headless")  # For headless mode
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-software-rasterizer")

    driver = uc.Chrome(options=options, use_subprocess=True)
    driver.maximize_window()
    return driver

def check_stock_status(driver):
    """
    Navigate to BESTBUY_URL and check if we see an in-stock 'Add to Cart' button
    or a 'Sold Out' button.
      - Returns "in_stock" if we see 'Add to Cart'.
      - Returns "sold_out" if we see 'Sold Out'.
      - Returns "oos" if neither applies or we timed out.
    """
    try:
        driver.get(BESTBUY_URL)
        print("[ACTION] Navigated to product page.")

        wait = WebDriverWait(driver, 15)
        atc_button = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "button.add-to-cart-button"))
        )

        button_text = atc_button.text.strip().lower()
        print(f"[DEBUG] Button text is: '{button_text}'")

        if "add to cart" in button_text:
            print("[IN STOCK] Found 'Add to Cart' button.")
            return "in_stock"
        elif "sold out" in button_text:
            print("[OUT OF STOCK] Found 'Sold Out' button. Will refresh sooner.")
            return "sold_out"
        else:
            print("[OUT OF STOCK] Button is neither 'Add to Cart' nor 'Sold Out'.")
            return "oos"

    except TimeoutException:
        print("[OUT OF STOCK] Timed out waiting for the Add to Cart button.")
        return "oos"
    except Exception as e:
        print(f"[ERROR] Unexpected issue in check_stock_status: {e}")
        return "oos"

def add_to_cart(driver):
    """
    Click the 'Add to Cart' button, then WAIT on the same page for confirmation
    that the item was added. Instead of refreshing if it doesn't appear quickly,
    we'll do a longer wait or repeated checks.

    Returns True if successfully confirmed, False otherwise.
    """
    try:
        add_btn = driver.find_element(By.CSS_SELECTOR, "button.add-to-cart-button")
        driver.execute_script("arguments[0].click();", add_btn)
        print("[ACTION] Clicked 'Add to Cart' button.")

        # --------------------------------------------------------------------
        # Long Wait (Example: 30 seconds)
        # Instead of returning immediately if it's not found in 5 seconds,
        # we'll wait up to 30 seconds. This helps if the site is slow or busy.
        # --------------------------------------------------------------------
        wait = WebDriverWait(driver, 30)  
        confirmation_btn = wait.until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "a.c-button-link.go-to-cart, a[data-test-id='go-to-cart']")
            )
        )
        # If we found that element, presumably the cart modal or link is visible
        print("[SUCCESS] Item was presumably added to cart (modal/link found).")
        return True

    except NoSuchElementException:
        print("[ERROR] Could not find 'Add to Cart' button.")
        return False
    except TimeoutException:
        print("[ERROR] Timed out waiting for 'Go to Cart' confirmation link (30s).")
        return False
    except Exception as e:
        print(f"[ERROR] Unexpected error while adding to cart: {e}")
        return False

def proceed_to_checkout(driver):
    """Go directly to the cart page, then click 'Checkout' if available."""
    try:
        driver.get("https://www.bestbuy.com/cart")
        print("[ACTION] Navigated to the cart page.")

        wait = WebDriverWait(driver, 10)
        checkout_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//button[@data-track='Checkout - Top']"))
        )
        driver.execute_script("arguments[0].click();", checkout_btn)
        print("[ACTION] Clicked 'Checkout' button.")

        # Wait until the CVV field is visible (confirm checkout page loaded)
        wait.until(EC.visibility_of_element_located((By.ID, "credit-card-cvv")))
        print("[SUCCESS] Checkout page loaded successfully.")

    except TimeoutException:
        print("[ERROR] Timed out finding 'Checkout' button or CVV field.")
    except Exception as e:
        print(f"[ERROR] Unexpected issue in proceed_to_checkout: {e}")

def switch_to_shipping(driver):
    """Click the 'Switch to shipping' button if present."""
    try:
        wait = WebDriverWait(driver, 5)
        switch_button = wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(., 'Switch to shipping')]")
            )
        )
        button_text = switch_button.text.strip().lower()
        print(f"[INFO] Found button with text: '{button_text}'")

        if "switch to shipping" in button_text:
            driver.execute_script("arguments[0].click();", switch_button)
            print("[ACTION] Clicked 'Switch to shipping' button.")
        else:
            print("[WARNING] Button text doesn't match 'Switch to shipping'.")

    except TimeoutException:
        print("[INFO] 'Switch to shipping' button not found. Skipping...")
    except Exception as e:
        print(f"[ERROR] Unexpected issue while switching fulfillment method: {e}")

def input_cvv(driver):
    """Input the CVV code into the relevant field on the payment screen."""
    try:
        wait = WebDriverWait(driver, 5)
        cvv_field = wait.until(EC.visibility_of_element_located((By.ID, "cvv")))
        cvv_field.clear()
        cvv_field.send_keys(CVV_CODE)
        print("[ACTION] Entered CVV code:", CVV_CODE)

    except TimeoutException:
        print("[ERROR] Timed out waiting for CVV field.")
    except Exception as e:
        print(f"[ERROR] Unexpected error in input_cvv: {e}")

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
        print("[ACTION] Clicked 'Place Your Order' button.")

        # Wait for an order confirmation indicator. Adjust selector if needed.
        wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".order-confirmation"))
        )
        print("[SUCCESS] Order placed (confirmation found).")

    except TimeoutException:
        print("[ERROR] Timed out waiting for order confirmation.")
    except Exception as e:
        print(f"[ERROR] Error in place_order: {e}")

def check_and_purchase(driver):
    status = check_stock_status(driver)

    if status == "in_stock":
        was_added = add_to_cart(driver)
        if was_added:
            proceed_to_checkout(driver)
            switch_to_shipping(driver)
            input_cvv(driver)
            place_order(driver)

            print("[INFO] Waiting 30 seconds post-order before exiting.")
            time.sleep(30)
        else:
            print("[INFO] Could not confirm item added to cart. Will retry later.")
        
        # Return random interval in the normal "in stock" range
        return random_interval(CHECK_INTERVAL)

    elif status == "sold_out":
        # Return random interval in the shorter "sold out" range
        return random_interval(SOLD_OUT_REFRESH_INTERVAL)

    else:  # status == "oos"
        # Return random interval in the normal out-of-stock range
        return random_interval(CHECK_INTERVAL)


def main():
    driver = setup_driver()
    logging.info("Starting Best Buy stock checker with your existing profile...")

    try:
        while True:
            sleep_time = check_and_purchase(driver)  # This function returns integer
            logging.info(f"Will check again in {sleep_time} seconds...\n")
            time.sleep(sleep_time)
    except KeyboardInterrupt:
        logging.warning("User interrupted. Exiting...")
    except Exception as e:
        logging.error("Unexpected main() error: %s", e)
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
