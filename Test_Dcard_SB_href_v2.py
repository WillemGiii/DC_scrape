"""Dcard Login — SeleniumBase 修正版 (基於 href 導航策略)

與 Test_Dcard_SB_href_debug.py 的差異：
    1. 修正 fill_login_info：
       - wait_for_element_clickable → WebDriverWait + EC.element_to_be_clickable
         (UC Mode 下 Driver 物件沒有 wait_for_element_clickable 方法)
    2. 完善 run_login_flow：
       - 新增「Cookies 已登入」偵測：導航至登入 URL 後，
         若 Cookies 有效，Dcard 會自動重新導向回首頁，
         此時應跳過 fill_login_info，避免在已登入頁面上找不到表單。

原理 (Why)：
    SeleniumBase 在 uc=True 模式下回傳的 Driver 物件實際上是
    seleniumbase.undetected.Chrome，它繼承的是 Selenium 原生
    webdriver.Chrome，並非 SeleniumBase 的 BaseCase。
    因此 wait_for_element_clickable 等 BaseCase 專屬方法不可用。
    解決方案：改用 Selenium 原生的 WebDriverWait + expected_conditions，
    這些 API 在任何 WebDriver 物件上都能使用。

Usage:
    python Test_Dcard_SB_href_v2.py
"""
import traceback
from pathlib import Path
from os import getenv

from dotenv import load_dotenv
from seleniumbase import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# ── 常數設定 ──────────────────────────────────────────────────────────
DCARD_URL: str = "https://www.dcard.tw/f"
LOGIN_LINK_CSS: str = "div[role='navigation'] > a[rel='nofollow']"
BASE_DIR: Path = Path(__file__).resolve().parent
PROFILE_DIR: Path = BASE_DIR / "chrome_profile"
ENV_PATH: Path = BASE_DIR / ".env"


def build_driver() -> Driver:
    """建立 SeleniumBase UC Mode 瀏覽器驅動。

    Returns:
        Driver: 已啟動的 SeleniumBase Driver 實例。

    Note:
        - uc=True:    啟用 Undetected Chrome 模式，自動繞過常見反爬蟲偵測。
        - locale:     設定瀏覽器語系為繁體中文。
        - user_data_dir: 指定 Chrome Profile 目錄，保留登入狀態 (Cookies)。
        - disable_features: 關閉通知提示。
    """
    driver = Driver(
        uc=True,
        locale="zh-TW",
        user_data_dir=str(PROFILE_DIR),
        chromium_arg="--disable-notifications",
    )
    driver.maximize_window()
    return driver


def get_body_text(driver: Driver) -> str:
    """取得頁面 <body> 的純文字內容（小寫化）。

    Args:
        driver: SeleniumBase Driver 實例。

    Returns:
        頁面 body 的小寫文字內容；若無法取得則回傳空字串。
    """
    try:
        return driver.get_text("body").lower()
    except Exception:
        return ""


def is_cloudflare_challenge(driver: Driver) -> bool:
    """檢查頁面是否正在顯示 Cloudflare 挑戰或攔截頁面。

    判斷方式：檢查頁面標題與 body 文字是否包含 Cloudflare 相關關鍵字。
    注意：此函式同時偵測「攔截」和「挑戰中」兩種狀態。

    Args:
        driver: SeleniumBase Driver 實例。

    Returns:
        True 表示目前頁面處於 Cloudflare 攔截或挑戰狀態。
    """
    title: str = (driver.get_title() or "").lower()
    body_text: str = get_body_text(driver)
    cf_markers: tuple[str, ...] = (
        "attention required",
        "sorry, you have been blocked",
        "unable to access dcard.tw",
        "just a moment",           # Cloudflare JS Challenge 頁面標題
        "checking your browser",   # Cloudflare 驗證中提示
        "verify you are human",    # Turnstile CAPTCHA 提示
    )
    return any(
        marker in title or marker in body_text
        for marker in cf_markers
    )


def handle_cloudflare_challenge(
    driver: Driver,
    max_retries: int = 3,
    wait_seconds: int = 8,
) -> None:
    """等待 Cloudflare 挑戰自動通過，必要時嘗試點擊 CAPTCHA。

    原理 (Why):
        Cloudflare JS Challenge 通常需要 3~10 秒才會自動通過。
        若出現 Turnstile CAPTCHA（勾選驗證），則需透過
        uc_gui_click_captcha() 模擬滑鼠點擊來完成。
        此函式會重試多次，每次等待指定秒數，避免過早判定為「被攔截」。

    Args:
        driver: SeleniumBase Driver 實例。
        max_retries: 最大重試次數（預設 3 次）。
        wait_seconds: 每次重試前的等待秒數（預設 8 秒）。

    Raises:
        RuntimeError: 所有重試皆失敗後仍被 Cloudflare 攔截時。
    """
    for attempt in range(1, max_retries + 1):
        if not is_cloudflare_challenge(driver):
            return  # 挑戰已通過，正常進入頁面
        print(
            f"[嘗試 {attempt}/{max_retries}] "
            f"偵測到 Cloudflare 挑戰，等待 {wait_seconds} 秒..."
        )
        driver.sleep(wait_seconds)
        # 若等待後仍在 Cloudflare 頁面，嘗試點擊 Turnstile CAPTCHA
        if is_cloudflare_challenge(driver):
            try:
                print("嘗試自動點擊 Cloudflare Turnstile CAPTCHA...")
                driver.uc_gui_click_captcha()
                driver.sleep(3)  # 給 CAPTCHA 驗證一點時間
            except Exception:
                print("自動點擊 CAPTCHA 失敗，將繼續重試...")
    # 最終檢查
    if is_cloudflare_challenge(driver):
        raise RuntimeError(
            "Dcard/Cloudflare blocked this automated browser after "
            f"{max_retries} retries. "
            "Please try: 1) deleting the chrome_profile folder, "
            "2) updating seleniumbase (pip install -U seleniumbase), "
            "3) using a normal browser to login first."
        )


def is_on_login_form(driver: Driver) -> bool:
    """檢查目前頁面是否位於 Dcard 登入表單。

    Args:
        driver: SeleniumBase Driver 實例。

    Returns:
        True 表示頁面上存在 email 或 password 輸入欄位。
    """
    return driver.is_element_present("input#email") or driver.is_element_present(
        "input#password"
    )


def is_probably_logged_in(driver: Driver) -> bool:
    """啟發式判斷是否已登入 Dcard。

    判斷邏輯：
        1. 當前網址包含 dcard.tw
        2. 不在 OAuth 認證頁面（URL 不含 service/_auth）
        3. 未被 Cloudflare 攔截
        4. 不在登入表單頁面

    Args:
        driver: SeleniumBase Driver 實例。

    Returns:
        True 表示可能已登入成功。
    """
    current_url: str = driver.get_current_url() or ""
    return (
        "dcard.tw" in current_url
        and "service/_auth" not in current_url
        and not is_cloudflare_challenge(driver)
        and not is_on_login_form(driver)
    )


def login(driver: Driver, timeout: int = 10) -> None:
    """開啟 Dcard 首頁，取得登入連結 href 並直接導航至登入頁面。

    策略差異 (Why):
        原版使用 wait_for_element_clickable + click，但在 React SPA 中，
        元素可能被 overlay 遮擋或尚未完成 hydration，導致 clickable 判定失敗。
        本版改為：
        1. WebDriverWait + EC.presence_of_element_located：
           只要求元素「存在於 DOM」，不要求可見或可互動。
        2. get_attribute('href')：從 <a> 元素取得目標 URL。
        3. driver.get(href)：直接導航，繞過前端渲染的所有障礙。

    Args:
        driver: SeleniumBase Driver 實例。
        timeout: WebDriverWait 的超時秒數（預設 10 秒）。

    Raises:
        RuntimeError: 當被 Cloudflare 攔截或找不到登入連結時。
    """
    driver.uc_open_with_reconnect(DCARD_URL, reconnect_time=6)
    handle_cloudflare_challenge(driver)
    # ── 使用 Selenium 原生 WebDriverWait 做顯式等待 ──────────────
    try:
        wait = WebDriverWait(driver, timeout)
        login_link = wait.until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, LOGIN_LINK_CSS)
            )
        )
    except Exception as exc:
        # 等不到 → 先檢查是否是 Cloudflare 的問題
        handle_cloudflare_challenge(driver)
        raise RuntimeError(
            f"在 {timeout} 秒內未找到登入連結 "
            f"(selector: {LOGIN_LINK_CSS})。"
        ) from exc
    # ── 取得 href 並直接導航 ──────────────────────────────────────
    href: str | None = login_link.get_attribute("href")
    if not href:
        raise RuntimeError(
            f"登入連結元素已找到，但 href 屬性為空。"
            f"元素 outerHTML: {login_link.get_attribute('outerHTML')}"
        )
    print(f"[login] 取得登入連結: {href}")
    driver.get(href)
    handle_cloudflare_challenge(driver)


def fill_login_info(driver: Driver, timeout: int = 20) -> None:
    """從 .env 讀取帳密並填入登入表單後送出。

    與 debug 版的差異 (Why)：
        UC Mode 下的 Driver 物件實際上是 seleniumbase.undetected.Chrome，
        它不具備 BaseCase 的 wait_for_element_clickable 方法。
        解法：改用 Selenium 原生 WebDriverWait + EC.element_to_be_clickable，
        這組 API 直接作用於 WebDriver 物件，不依賴 SeleniumBase 封裝。

    Args:
        driver: SeleniumBase Driver 實例。
        timeout: 等待表單元素出現的超時秒數。

    Raises:
        ValueError: 當 .env 中缺少 Account 或 Password 時。
        RuntimeError: 當被 Cloudflare 攔截或表單元素未出現時。
    """
    load_dotenv(ENV_PATH)
    account: str | None = getenv("Account")
    password: str | None = getenv("Password")
    if not account or not password:
        raise ValueError("Please set Account and Password in .env")

    handle_cloudflare_challenge(driver)

    # ── 使用 Selenium 原生 WebDriverWait 等待表單元素 ─────────────
    try:
        wait = WebDriverWait(driver, timeout)
        wait.until(
            EC.visibility_of_element_located(
                (By.CSS_SELECTOR, "input#email")
            )
        )
        wait.until(
            EC.visibility_of_element_located(
                (By.CSS_SELECTOR, "input#password")
            )
        )
        wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, 'button[type="submit"]')
            )
        )
    except Exception as exc:
        handle_cloudflare_challenge(driver)
        raise RuntimeError(
            "The email/password login form was not available before timeout."
        ) from exc

    driver.type("input#email", account)
    driver.type("input#password", password)
    driver.click('button[type="submit"]')


def wait_for_login_result(driver: Driver, timeout: int = 30) -> None:
    """等待登入程序完成並驗證結果。

    Args:
        driver: SeleniumBase Driver 實例。
        timeout: 等待登入完成的超時秒數。

    Raises:
        RuntimeError: 登入超時或被 Cloudflare 攔截時。
    """
    for _ in range(timeout):
        if is_probably_logged_in(driver):
            return
        driver.sleep(1)
    handle_cloudflare_challenge(driver)
    raise RuntimeError(
        "Login did not finish before timeout. Manual verification may be required."
    )


def wait_for_manual_login(driver: Driver, timeout: int = 180) -> None:
    """等待使用者在瀏覽器中手動完成登入或驗證。

    Args:
        driver: SeleniumBase Driver 實例。
        timeout: 等待手動登入的超時秒數。

    Raises:
        RuntimeError: 手動登入超時或被 Cloudflare 攔截時。
    """
    print("Complete Dcard login or verification in the opened browser window.")
    print(f"Waiting up to {timeout} seconds for a logged-in Dcard page...")
    for _ in range(timeout):
        if is_probably_logged_in(driver):
            return
        driver.sleep(1)
    handle_cloudflare_challenge(driver)
    raise RuntimeError("Manual login was not completed before timeout.")


def run_login_flow(timeout: int = 20, allow_manual: bool = True) -> Driver:
    """執行完整的 Dcard 登入流程（修正版）。

    與 debug 版的差異 (Why)：
        1. 新增「Cookies 已登入」偵測：
           當 chrome_profile 已保存有效的登入 Cookies 時，
           Dcard OAuth 頁面會自動將使用者重新導向回首頁。
           此時頁面上沒有 email/password 表單，
           若直接呼叫 fill_login_info 會觸發 TimeoutException。
           修正：在 login() 之後先呼叫 is_probably_logged_in()，
           若已登入則直接跳過整個填表流程。

        2. 修正 except RuntimeError → except Exception：
           Selenium 的 TimeoutException、NoSuchElementException 等
           並非 RuntimeError 的子類別，原版無法攔截。

        3. 保留 traceback.print_exc() 完整輸出堆疊追蹤。

    流程：
        1. 建立 UC Mode 瀏覽器
        2. 開啟 Dcard 並透過 href 導航至登入頁面
        3. 檢查 Cookies 是否已自動完成登入
           - 若已登入 → 跳過步驟 4、5
           - 若未登入 → 繼續
        4. 自動填入帳密並送出
        5. 若自動登入失敗且 allow_manual=True，則等待手動登入

    Args:
        timeout: 各步驟的等待超時秒數。
        allow_manual: 是否允許在自動登入失敗時退回手動登入。

    Returns:
        登入完成的 SeleniumBase Driver 實例。

    Raises:
        Exception: 登入失敗且不允許手動登入時，重新拋出原始例外。
    """
    driver: Driver = build_driver()
    login(driver, timeout=10)

    # ── 檢查 Cookies 是否已自動完成登入 ───────────────────────────
    # 等待頁面穩定（OAuth 重導向需要數秒）
    driver.sleep(3)
    if is_probably_logged_in(driver):
        print("[run_login_flow] Cookies 有效，已自動登入，跳過填表流程。")
        print("Dcard login flow finished. Current URL:", driver.get_current_url())
        return driver

    # ── Cookies 無效，需要填表登入 ────────────────────────────────
    print("[run_login_flow] 未偵測到已登入狀態，開始自動填表登入...")
    try:
        fill_login_info(driver, timeout=timeout)
        wait_for_login_result(driver)
    except Exception:
        # ── 印出完整堆疊追蹤，方便除錯 ────────────────────────────
        print("\n" + "=" * 60)
        print("⚠️  自動登入過程發生例外，完整 traceback 如下：")
        print("=" * 60)
        traceback.print_exc()
        print("=" * 60 + "\n")

        if not allow_manual:
            raise
        handle_cloudflare_challenge(driver)
        wait_for_manual_login(driver)

    print("Dcard login flow finished. Current URL:", driver.get_current_url())
    return driver


# ── 主程式入口 ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    driver = run_login_flow()
    # 完成後可手動關閉瀏覽器：
    driver.quit()
