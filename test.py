from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException, ElementNotInteractableException
import time, os

BASE = "https://ecommerce-playground.lambdatest.io"
HOME = f"{BASE}/index.php?route=common/home"
REGISTER = f"{BASE}/index.php?route=account/register"
LOGIN = f"{BASE}/index.php?route=account/login"
ACCOUNT = f"{BASE}/index.php?route=account/account"
SEARCH_ANY = "route=product/search"
PASSWORD = "StrongPass!123"

# ---------- helpers ----------
def uniq_email() -> str:
    return f"alexi+{int(time.time()*1000)}@gmail.com"

def ss(driver, name):
    path = os.path.abspath(f"screenshot_{int(time.time())}_{name}.png")
    driver.save_screenshot(path)

def wait_click(driver, locator, timeout=12):
    el = WebDriverWait(driver, timeout).until(EC.element_to_be_clickable(locator))
    el.click()
    return el

def wait_visible(driver, locator, timeout=12):
    return WebDriverWait(driver, timeout).until(EC.visibility_of_element_located(locator))

def best_effort_dismiss_cookies(driver):
    try:
        WebDriverWait(driver, 5).until(EC.element_to_be_clickable((
            By.XPATH, "//button[contains(., 'Allow') or contains(., 'Accept') or contains(., 'I agree')]"
        ))).click()
    except TimeoutException:
        pass

def safe_check(driver, checkbox_locator, label_locator=None):
    cb = driver.find_element(*checkbox_locator)
    if cb.is_selected():
        return
    try:
        if label_locator:
            lbl = driver.find_element(*label_locator)
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", lbl)
            lbl.click()
        else:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", cb)
            cb.click()
    except (ElementClickInterceptedException, ElementNotInteractableException):
        driver.execute_script("arguments[0].click();", cb)

def is_logged_in(driver) -> bool:
    driver.get(ACCOUNT)
    return ("route=account/login" not in driver.current_url.lower()) and bool(
        driver.find_elements(By.XPATH, "//a[contains(@href,'route=account/logout')]")
    )

def do_login(driver, email: str) -> bool:
    driver.get(LOGIN)
    best_effort_dismiss_cookies(driver)
    try:
        email_box = wait_visible(driver, (By.ID, "input-email"), timeout=8)
        email_box.clear()
        email_box.send_keys(email)
        driver.find_element(By.ID, "input-password").send_keys(PASSWORD)
        wait_click(driver, (By.CSS_SELECTOR, "input[value='Login'], button[type='submit']"))
    except TimeoutException:
        ss(driver, "login_inputs_missing")
        return False
    return is_logged_in(driver)

def open_register_via_header(driver):
    driver.get(HOME)
    best_effort_dismiss_cookies(driver)
    try:
        my_account = WebDriverWait(driver, 8).until(EC.element_to_be_clickable((
            By.XPATH, "//a[translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='my account' or contains(@href,'route=account/account')]"
        )))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", my_account)
        my_account.click()
    except TimeoutException:
        driver.get(REGISTER)
    try:
        wait_click(driver, (By.XPATH, "//a[normalize-space()='Register' or contains(@href,'route=account/register')]"), timeout=6)
    except TimeoutException:
        if "route=account/register" not in driver.current_url:
            driver.get(REGISTER)

# ---------- flows ----------
def register_account(driver) -> str:
    open_register_via_header(driver)
    best_effort_dismiss_cookies(driver)

    wait_visible(driver, (By.ID, "input-firstname")).send_keys("Alexi")
    driver.find_element(By.ID, "input-lastname").send_keys("Hayek")
    email = uniq_email()
    driver.find_element(By.ID, "input-email").send_keys(email)
    driver.find_element(By.ID, "input-telephone").send_keys("+61 400 000 001")
    driver.find_element(By.ID, "input-password").send_keys(PASSWORD)
    driver.find_element(By.ID, "input-confirm").send_keys(PASSWORD)

    safe_check(driver, (By.ID, "input-agree"), (By.CSS_SELECTOR, "label[for='input-agree']"))

    submit = driver.find_element(By.CSS_SELECTOR, "input[type='submit'], button[type='submit']")
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", submit)
    try:
        wait_click(driver, (By.CSS_SELECTOR, "input[type='submit'], button[type='submit']"))
    except Exception:
        driver.execute_script("arguments[0].click();", submit)

    url = driver.current_url

    if "route=account/success" in url or driver.find_elements(By.XPATH, "//*[contains(., 'Your Account Has Been Created!')]"):
        try:
            wait_click(driver, (By.LINK_TEXT, "Continue"), timeout=5)
        except TimeoutException:
            pass
        return email

    if is_logged_in(driver):
        return email

    if "route=account/login" in url.lower() or SEARCH_ANY in url or "route=common/home" in url or BASE in url:
        if do_login(driver, email):
            return email

    errs = [e.text.strip() for e in driver.find_elements(By.CSS_SELECTOR, ".text-danger, .alert-danger") if e.text.strip()]
    if errs:
        ss(driver, "register_validation_error")
        raise RuntimeError("Registration failed: " + "; ".join(errs))
    ss(driver, "register_unknown_state")
    raise RuntimeError("Registration ended in unknown state.")

def ensure_logged_in(driver, email: str):
    if is_logged_in(driver):
        return
    if not do_login(driver, email):
        ss(driver, "login_failed")
        raise RuntimeError("Login failed.")

def add_to_cart(driver):
    driver.get(f"{BASE}/index.php?route=product/search&search=HTC%20Touch%20HD")
    best_effort_dismiss_cookies(driver)

    product_card = wait_visible(driver, (
        By.XPATH,
        "//a[normalize-space()='HTC Touch HD']/ancestor::*[contains(@class,'product-grid') or contains(@class,'product-layout') or contains(@class,'product-thumb')]"
    ), timeout=12)

    add_btn = None
    candidates = [
        (By.XPATH, ".//button[contains(., 'Add to Cart')]"),
        (By.XPATH, ".//button[contains(@title,'Add to Cart') or contains(@data-original-title,'Add to Cart')]"),
        (By.CSS_SELECTOR, "button[onclick*='cart.add'], button[onclick*='cart.addCart'], button[class*='add-to-cart']")
    ]
    for loc in candidates:
        try:
            add_btn = WebDriverWait(product_card, 4).until(EC.element_to_be_clickable(loc))
            break
        except TimeoutException:
            continue

    if not add_btn:
        product_card.find_element(By.XPATH, ".//a[normalize-space()='HTC Touch HD']").click()
        add_btn = wait_visible(driver, (By.ID, "button-cart"), timeout=10)

    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", add_btn)
    try:
        add_btn.click()
    except (ElementClickInterceptedException, ElementNotInteractableException):
        driver.execute_script("arguments[0].click();", add_btn)

    try:
        wait_visible(driver, (By.XPATH, "//*[contains(@class,'alert') and contains(., 'Success')]"), timeout=8)
    except TimeoutException:
        try:
            wait_visible(driver, (By.XPATH, "//*[contains(., 'item(s)') and contains(., '$')]"), timeout=6)
        except TimeoutException:
            ss(driver, "cart_no_feedback")
            raise RuntimeError("Add to cart produced no visible success indicator.")

# ---------- entrypoint ----------
def main():
    opts = webdriver.ChromeOptions()
    driver = webdriver.Chrome(options=opts)
    driver.set_window_size(1280, 900)

    try:
        driver.get(HOME)
        email = register_account(driver)
        ensure_logged_in(driver, email)
        add_to_cart(driver)
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
