"""
╔══════════════════════════════════════════════════════════════╗
║     Universal AI Browser Bot — Multi-Browser Edition         ║
║                                                              ║
║  Works on ANY website. Selenium handles ALL mouse actions.   ║
║  No hardcoded pixel coordinates — everything is dynamic.     ║
║                                                              ║
║  Examples:                                                   ║
║   > "open bybit btc chart"                                   ║
║   > "open btc usd chart on bybit and draw a trend line"      ║
║   > "open tradingview btcusdt"                               ║
║   > "draw a trend line"                                      ║
║   > "add RSI indicator"                                      ║
║   > "switch to 4 hour timeframe"                             ║
║   > "take a screenshot"                                      ║
╚══════════════════════════════════════════════════════════════╝

REQUIREMENTS:
    pip install selenium webdriver-manager openai requests

BROWSER SELECTION:
    Set PREFERRED_BROWSER to: "auto", "chrome", "edge", or "firefox"

HOW TO RUN:
    python cursormodel.py
"""

import time
import os
import json
import shutil
import requests
from gemini_client import GeminiClient

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementNotInteractableException, StaleElementReferenceException
)

# ── Browser-specific imports ──────────────────────────────────
from selenium.webdriver.chrome.service  import Service as ChromeService
from selenium.webdriver.chrome.options  import Options as ChromeOptions
from selenium.webdriver.edge.service    import Service as EdgeService
from selenium.webdriver.edge.options    import Options as EdgeOptions
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options as FirefoxOptions

try:
    from webdriver_manager.chrome    import ChromeDriverManager
    from webdriver_manager.microsoft import EdgeChromiumDriverManager
    from webdriver_manager.firefox   import GeckoDriverManager
    AUTO_INSTALL = True
except ImportError:
    AUTO_INSTALL = False


# ═════════════════════════════════════════════════════════════
#  ⚙️  CONFIGURATION
# ═════════════════════════════════════════════════════════════
LM_STUDIO_API_URL = os.environ.get("LM_STUDIO_API_URL", "http://127.0.0.1:1234/v1")
LM_STUDIO_API_KEY = os.environ.get("LM_STUDIO_API_KEY", "lm-studio")
LM_STUDIO_MODEL   = os.environ.get("LM_STUDIO_MODEL",   "google/gemma-3-4b")
GEMINI_MODEL      = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
HEADLESS_MODE     = False
SLOW_DOWN         = 0.9

# Set to "auto", "chrome", "edge", or "firefox"
PREFERRED_BROWSER = "auto"


# ═════════════════════════════════════════════════════════════
#  🔧 LOCAL DRIVER FINDERS — No internet download needed
# ═════════════════════════════════════════════════════════════

def find_local_edge_driver() -> str:
    roots = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application",
        r"C:\Program Files\Microsoft\Edge\Application",
        os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Local\Microsoft\Edge\Application"),
    ]
    for root in roots:
        if not os.path.isdir(root):
            continue
        direct = os.path.join(root, "msedgedriver.exe")
        if os.path.exists(direct):
            print(f"✅ Found EdgeDriver: {direct}")
            return direct
        try:
            for entry in sorted(os.listdir(root), reverse=True):
                cand = os.path.join(root, entry, "msedgedriver.exe")
                if os.path.exists(cand):
                    print(f"✅ Found EdgeDriver: {cand}")
                    return cand
        except Exception:
            pass
    return None


def find_local_chrome_driver() -> str:
    roots = [
        r"C:\Program Files\Google\Chrome\Application",
        r"C:\Program Files (x86)\Google\Chrome\Application",
        os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Local\Google\Chrome\Application"),
    ]
    for root in roots:
        if not os.path.isdir(root):
            continue
        direct = os.path.join(root, "chromedriver.exe")
        if os.path.exists(direct):
            print(f"✅ Found ChromeDriver: {direct}")
            return direct
        try:
            for entry in sorted(os.listdir(root), reverse=True):
                cand = os.path.join(root, entry, "chromedriver.exe")
                if os.path.exists(cand):
                    print(f"✅ Found ChromeDriver: {cand}")
                    return cand
        except Exception:
            pass
    return None


def find_local_firefox_driver() -> str:
    checks = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "geckodriver.exe"),
        os.path.join(os.getcwd(), "geckodriver.exe"),
        r"C:\geckodriver\geckodriver.exe",
        r"C:\Program Files\geckodriver\geckodriver.exe",
    ]
    for p in checks:
        if os.path.exists(p):
            print(f"✅ Found GeckoDriver: {p}")
            return p
    found = shutil.which("geckodriver")
    if found:
        print(f"✅ Found GeckoDriver in PATH: {found}")
        return found
    return None


# ═════════════════════════════════════════════════════════════
#  🔍 BROWSER DETECTOR
# ═════════════════════════════════════════════════════════════

def detect_available_browser():
    browsers = {
        "chrome": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Local\Google\Chrome\Application\chrome.exe"),
            r"C:\Users\Admin\AppData\Local\Google\Chrome\Application\chrome.exe",
            "/usr/bin/google-chrome", "/usr/bin/chromium-browser",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ],
        "edge": [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Local\Microsoft\Edge\Application\msedge.exe"),
            "/usr/bin/microsoft-edge",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ],
        "firefox": [
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
            os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Local\Mozilla Firefox\firefox.exe"),
            "/usr/bin/firefox",
            "/Applications/Firefox.app/Contents/MacOS/firefox",
        ],
    }
    for name, paths in browsers.items():
        for path in paths:
            if os.path.exists(path):
                print(f"✅ Found {name.title()} at: {path}")
                return name, path
    return None, None


# ═════════════════════════════════════════════════════════════
#  🖱️  SELENIUM ACTION HELPERS
#  All mouse interactions go through these — no raw coordinates
# ═════════════════════════════════════════════════════════════

def selenium_click(driver, element):
    """
    Click an element using Selenium ActionChains.
    Tries: ActionChains move+click → JavaScript click → direct click
    """
    try:
        ActionChains(driver).move_to_element(element).click().perform()
        return True
    except Exception:
        pass
    try:
        driver.execute_script("arguments[0].click();", element)
        return True
    except Exception:
        pass
    try:
        element.click()
        return True
    except Exception:
        return False


def selenium_hover(driver, element):
    """Hover over an element using ActionChains."""
    try:
        ActionChains(driver).move_to_element(element).perform()
        return True
    except Exception:
        return False


def selenium_right_click(driver, element):
    """Right-click an element using ActionChains."""
    try:
        ActionChains(driver).move_to_element(element).context_click().perform()
        return True
    except Exception:
        return False


def selenium_double_click(driver, element):
    """Double-click an element using ActionChains."""
    try:
        ActionChains(driver).move_to_element(element).double_click().perform()
        return True
    except Exception:
        return False


def selenium_canvas_click(driver, canvas, x_pct: float, y_pct: float):
    """
    Click a canvas element at a position defined by PERCENTAGE of canvas size.
    x_pct=0.25 means 25% from left edge, y_pct=0.7 means 70% from top.
    Selenium calculates the actual pixel offset from the canvas size at runtime.
    NO hardcoded pixel values — all positions are relative percentages.
    """
    w = canvas.size["width"]
    h = canvas.size["height"]
    # Convert percentages to offsets FROM canvas CENTER (Selenium's move_to_element_with_offset
    # uses center as origin — so we subtract half width/height)
    offset_x = int((x_pct * w) - (w / 2))
    offset_y = int((y_pct * h) - (h / 2))
    try:
        ActionChains(driver)\
            .move_to_element_with_offset(canvas, offset_x, offset_y)\
            .click()\
            .perform()
        return True
    except Exception:
        return False


def find_element_multi(driver, selectors: list, timeout: float = 5.0):
    """
    Try multiple CSS selectors in order. Returns first element found or None.
    Selectors can be (By.XXX, value) tuples or plain CSS strings.
    """
    end = time.time() + timeout
    while time.time() < end:
        for sel in selectors:
            try:
                if isinstance(sel, tuple):
                    by, val = sel
                else:
                    by, val = By.CSS_SELECTOR, sel
                el = driver.find_element(by, val)
                if el.is_displayed():
                    return el
            except Exception:
                pass
        time.sleep(0.3)
    return None


def wait_for_element(driver, selectors: list, timeout: float = 8.0):
    """Wait until any selector in the list finds a visible, clickable element."""
    end = time.time() + timeout
    while time.time() < end:
        for sel in selectors:
            try:
                if isinstance(sel, tuple):
                    by, val = sel
                else:
                    by, val = By.CSS_SELECTOR, sel
                el = WebDriverWait(driver, 1).until(
                    EC.element_to_be_clickable((by, val))
                )
                return el
            except Exception:
                pass
    return None


# ═════════════════════════════════════════════════════════════
#  BROWSER BOT
# ═════════════════════════════════════════════════════════════

class UniversalBot:
    """
    Universal browser automation bot.
    Selenium handles ALL mouse actions — clicks, hovers, right-clicks, canvas drawing.
    Works on ANY website.
    """

    def __init__(self, headless=HEADLESS_MODE, preferred_browser=PREFERRED_BROWSER):
        self.driver  = self._launch_browser(headless, preferred_browser)
        self.wait    = WebDriverWait(self.driver, 20)
        print("✅ Bot ready.")

    # ── Browser launchers ─────────────────────────────────────

    def _launch_browser(self, headless, preferred):
        if preferred == "auto":
            name, path = detect_available_browser()
            if not name:
                raise RuntimeError("❌ No browser found. Install Chrome, Edge, or Firefox.")
        else:
            name, path = preferred.lower(), None
            print(f"🌐 Preferred browser: {name.title()}")

        print(f"🚀 Launching {name.title()}...")
        if name == "chrome":   return self._start_chrome(headless, path)
        elif name == "edge":   return self._start_edge(headless, path)
        elif name == "firefox":return self._start_firefox(headless, path)
        else:
            raise ValueError(f"Unknown browser '{name}'")

    def _start_chrome(self, headless, binary=None):
        opts = ChromeOptions()
        opts.add_argument("--start-maximized")
        opts.add_argument("--disable-notifications")
        opts.add_argument("--disable-popup-blocking")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        if headless:
            opts.add_argument("--headless=new")
            opts.add_argument("--window-size=1920,1080")
        if binary: opts.binary_location = binary
        local = find_local_chrome_driver()
        if local:   svc = ChromeService(executable_path=local)
        elif AUTO_INSTALL:
            try: svc = ChromeService(ChromeDriverManager().install())
            except: svc = ChromeService()
        else: svc = ChromeService()
        drv = webdriver.Chrome(service=svc, options=opts)
        drv.execute_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        print("✅ Chrome launched!")
        return drv

    def _start_edge(self, headless, binary=None):
        opts = EdgeOptions()
        opts.add_argument("--start-maximized")
        opts.add_argument("--disable-notifications")
        opts.add_argument("--disable-popup-blocking")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        if headless:
            opts.add_argument("--headless=new")
            opts.add_argument("--window-size=1920,1080")
        if binary: opts.binary_location = binary
        local = find_local_edge_driver()
        if local:
            svc = EdgeService(executable_path=local)
        else:
            print("⚠️  Local EdgeDriver not found, trying fallback...")
            if AUTO_INSTALL:
                try: svc = EdgeService(EdgeChromiumDriverManager().install())
                except: svc = EdgeService()
            else: svc = EdgeService()
        drv = webdriver.Edge(service=svc, options=opts)
        drv.execute_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        print("✅ Edge launched!")
        return drv

    def _start_firefox(self, headless, binary=None):
        opts = FirefoxOptions()
        opts.set_preference("dom.webnotifications.enabled", False)
        opts.set_preference("dom.push.enabled", False)
        if headless:
            opts.add_argument("--headless")
            opts.add_argument("--width=1920")
            opts.add_argument("--height=1080")
        if binary: opts.binary_location = binary
        local = find_local_firefox_driver()
        if local:   svc = FirefoxService(executable_path=local)
        elif AUTO_INSTALL:
            try: svc = FirefoxService(GeckoDriverManager().install())
            except: svc = FirefoxService()
        else: svc = FirefoxService()
        drv = webdriver.Firefox(service=svc, options=opts)
        drv.maximize_window()
        print("✅ Firefox launched!")
        return drv

    # ── Helpers ───────────────────────────────────────────────

    def _pause(self, s=None):
        time.sleep(s if s is not None else SLOW_DOWN)

    def _close_popups(self):
        """Dismiss cookie banners and popups using Selenium element clicks."""
        dismiss_texts = [
            "Accept", "Accept all", "Accept All", "Accept Cookies",
            "Got it", "I agree", "Close", "Dismiss", "No, thanks",
            "Maybe later", "Not now", "Continue", "OK", "Okay"
        ]
        # Try text-based dismissal
        for text in dismiss_texts:
            try:
                btn = self.driver.find_element(
                    By.XPATH,
                    f"//button[normalize-space(text())='{text}' or "
                    f"contains(normalize-space(text()),'{text}')]"
                )
                if btn.is_displayed() and btn.is_enabled():
                    selenium_click(self.driver, btn)
                    self._pause(0.4)
            except Exception:
                pass
        # Try selector-based dismissal
        popup_selectors = [
            "button[id*='accept']",
            "button[id*='close']",
            "button.js-close",
            "[data-name='close-button']",
            "[aria-label='Close']",
            "[aria-label='Dismiss']",
            ".modal-close",
            ".popup-close",
            ".dialog-close",
        ]
        for sel in popup_selectors:
            try:
                btn = self.driver.find_element(By.CSS_SELECTOR, sel)
                if btn.is_displayed():
                    selenium_click(self.driver, btn)
                    self._pause(0.3)
            except Exception:
                pass

    def _get_best_canvas(self):
        """
        Find the main chart canvas on the page.
        Returns the largest visible canvas element — works on any charting site.
        """
        candidates = self.driver.find_elements(By.CSS_SELECTOR, "canvas")
        best = None
        best_area = 0
        for c in candidates:
            try:
                if not c.is_displayed():
                    continue
                w = c.size.get("width", 0)
                h = c.size.get("height", 0)
                area = w * h
                if area > best_area and w > 100 and h > 100:
                    best_area = area
                    best = c
            except Exception:
                pass
        return best

    # ─────────────────────────────────────────────────────────
    #  CORE BROWSER ACTIONS
    # ─────────────────────────────────────────────────────────

    def navigate_to_url(self, url: str) -> str:
        """Navigate to any URL."""
        if not url.startswith("http"):
            url = "https://" + url
        self.driver.get(url)
        self._pause(3)
        self._close_popups()
        return f"Navigated to: {url}"

    def open_website(self, site: str) -> str:
        """Open a well-known site by name: tradingview, bybit, binance, google, coinmarketcap, coingecko"""
        urls = {
            "tradingview":   "https://www.tradingview.com/chart/",
            "bybit":         "https://www.bybit.com/trade/usdt/BTCUSDT",
            "binance":       "https://www.binance.com/en/trade/BTC_USDT",
            "google":        "https://www.google.com",
            "coinmarketcap": "https://coinmarketcap.com",
            "coingecko":     "https://www.coingecko.com",
        }
        url = urls.get(site.lower().strip(), f"https://www.{site.lower()}.com")
        self.driver.get(url)
        self._pause(3)
        self._close_popups()
        return f"Opened {site}: {url}"

    def search_google(self, query: str) -> str:
        """Search Google for a query."""
        self.driver.get(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        self._pause(2)
        return f"Searched Google for: {query}"

    def click_element(self, css_selector: str = "", text: str = "") -> str:
        """
        Click any element on the page.
        Uses Selenium ActionChains move_to_element + click — no coordinates.
        """
        el = None
        if css_selector:
            el = wait_for_element(self.driver, [css_selector], timeout=8)
        elif text:
            el = wait_for_element(self.driver, [
                (By.XPATH, f"//button[contains(normalize-space(.),'{text}')]"),
                (By.XPATH, f"//a[contains(normalize-space(.),'{text}')]"),
                (By.XPATH, f"//*[@title='{text}']"),
                (By.XPATH, f"//*[@aria-label='{text}']"),
                (By.XPATH, f"//*[normalize-space(text())='{text}']"),
                (By.XPATH, f"//*[contains(text(),'{text}')]"),
            ], timeout=8)

        if el is None:
            return f"Could not find element: {css_selector or text}"

        if selenium_click(self.driver, el):
            self._pause()
            return f"Clicked: {css_selector or text}"
        return f"Could not click element: {css_selector or text}"

    def hover_element(self, css_selector: str = "", text: str = "") -> str:
        """Hover the mouse over any element on the page using Selenium ActionChains."""
        el = None
        if css_selector:
            el = find_element_multi(self.driver, [css_selector])
        elif text:
            el = find_element_multi(self.driver, [
                (By.XPATH, f"//*[contains(text(),'{text}')]"),
                (By.XPATH, f"//*[@title='{text}']"),
                (By.XPATH, f"//*[@aria-label='{text}']"),
            ])
        if el and selenium_hover(self.driver, el):
            self._pause(0.5)
            return f"Hovered over: {css_selector or text}"
        return f"Could not hover over element: {css_selector or text}"

    def right_click_element(self, css_selector: str = "", text: str = "") -> str:
        """Right-click any element using Selenium ActionChains context_click."""
        el = None
        if css_selector:
            el = find_element_multi(self.driver, [css_selector])
        elif text:
            el = find_element_multi(self.driver, [
                (By.XPATH, f"//*[contains(text(),'{text}')]"),
            ])
        if el and selenium_right_click(self.driver, el):
            self._pause(0.5)
            return f"Right-clicked: {css_selector or text}"
        return f"Could not right-click: {css_selector or text}"

    def double_click_element(self, css_selector: str = "", text: str = "") -> str:
        """Double-click any element using Selenium ActionChains double_click."""
        el = None
        if css_selector:
            el = find_element_multi(self.driver, [css_selector])
        elif text:
            el = find_element_multi(self.driver, [
                (By.XPATH, f"//*[contains(text(),'{text}')]"),
            ])
        if el and selenium_double_click(self.driver, el):
            self._pause(0.5)
            return f"Double-clicked: {css_selector or text}"
        return f"Could not double-click: {css_selector or text}"

    def type_text(self, text: str, css_selector: str = "") -> str:
        """Type text into an input field."""
        try:
            if css_selector:
                el = self.driver.find_element(By.CSS_SELECTOR, css_selector)
            else:
                el = self.driver.switch_to.active_element
            el.clear()
            el.send_keys(text)
            self._pause(0.5)
            return f"Typed: '{text}'"
        except Exception as e:
            return f"Could not type text: {e}"

    def press_key(self, key: str) -> str:
        """Press a keyboard key: enter, escape, tab, ctrl+z, ctrl+a, up, down, left, right"""
        key_map = {
            "enter": Keys.RETURN, "escape": Keys.ESCAPE, "esc": Keys.ESCAPE,
            "tab": Keys.TAB, "backspace": Keys.BACK_SPACE, "delete": Keys.DELETE,
            "up": Keys.ARROW_UP, "down": Keys.ARROW_DOWN,
            "left": Keys.ARROW_LEFT, "right": Keys.ARROW_RIGHT,
        }
        body = self.driver.find_element(By.TAG_NAME, "body")
        k = key.lower().strip()
        if "ctrl+" in k:
            char = k.replace("ctrl+", "")
            body.send_keys(Keys.CONTROL + char)
        elif k in key_map:
            body.send_keys(key_map[k])
        else:
            body.send_keys(k)
        self._pause(0.3)
        return f"Pressed key: {key}"

    def scroll_page(self, direction: str = "down", amount: int = 300) -> str:
        """Scroll the page using JavaScript."""
        pixels = amount if direction == "down" else -amount
        self.driver.execute_script(f"window.scrollBy(0, {pixels})")
        self._pause(0.5)
        return f"Scrolled {direction} {amount}px"

    def get_page_text(self) -> str:
        """Get visible page text."""
        try:
            return f"Page:\n{self.driver.find_element(By.TAG_NAME,'body').text[:3000]}"
        except Exception as e:
            return f"Error: {e}"

    def get_current_url(self) -> str:
        return f"URL: {self.driver.current_url}"

    def take_screenshot(self, filename: str = "screenshot.png") -> str:
        path = os.path.abspath(filename)
        self.driver.save_screenshot(path)
        return f"Screenshot saved: {path}"

    def go_back(self) -> str:
        self.driver.back()
        self._pause(1.5)
        return "Went back"

    def refresh_page(self) -> str:
        self.driver.refresh()
        self._pause(2)
        return "Page refreshed"

    # ─────────────────────────────────────────────────────────
    #  BYBIT
    # ─────────────────────────────────────────────────────────

    def open_bybit(self) -> str:
        """Open Bybit BTC/USDT trading chart."""
        self.driver.get("https://www.bybit.com/trade/usdt/BTCUSDT")
        self._pause(4)
        self._close_popups()
        return "Opened Bybit — BTCUSDT chart"

    def open_bybit_chart(self, symbol: str = "BTCUSDT") -> str:
        """
        Open a specific pair on Bybit.
        Accepts: BTCUSDT, ETHUSDT, BTC, ETH, bitcoin, ethereum, etc.
        """
        name_map = {
            "BTC":"BTCUSDT","BITCOIN":"BTCUSDT","BTC/USDT":"BTCUSDT","BTCUSD":"BTCUSDT",
            "ETH":"ETHUSDT","ETHEREUM":"ETHUSDT","ETH/USDT":"ETHUSDT",
            "SOL":"SOLUSDT","SOLANA":"SOLUSDT",
            "BNB":"BNBUSDT","XRP":"XRPUSDT","RIPPLE":"XRPUSDT",
            "DOGE":"DOGEUSDT","DOGECOIN":"DOGEUSDT",
            "ADA":"ADAUSDT","CARDANO":"ADAUSDT",
            "MATIC":"MATICUSDT","AVAX":"AVAXUSDT",
        }
        s = symbol.upper().strip().replace(" ","").replace("-","")
        s = name_map.get(s, s)
        if not s.endswith("USDT"):
            s = s + "USDT"
        url = f"https://www.bybit.com/trade/usdt/{s}"
        print(f"🌐 Opening: {url}")
        self.driver.get(url)
        self._pause(4)
        self._close_popups()
        return f"Opened Bybit chart: {s}"

    # ─────────────────────────────────────────────────────────
    #  TRADINGVIEW
    # ─────────────────────────────────────────────────────────

    def open_tradingview(self) -> str:
        """Open TradingView chart page."""
        self.driver.get("https://www.tradingview.com/chart/")
        self._pause(4)
        self._close_popups()
        return "Opened TradingView"

    def open_symbol(self, symbol: str) -> str:
        """Search and open a symbol on TradingView (BTCUSDT, EURUSD, AAPL, etc.)"""
        symbol = symbol.upper().strip()
        # Try clicking the symbol search button
        search_btn = find_element_multi(self.driver, [
            "#header-toolbar-symbol-search",
            "[data-name='symbol-search-items-dialog-button']",
            "[id*='symbol-search']",
            "[class*='symbolSearch']",
        ], timeout=5)

        if search_btn:
            selenium_click(self.driver, search_btn)
        else:
            # Keyboard shortcut fallback
            self.driver.find_element(By.TAG_NAME, "body").send_keys("/")

        self._pause(1.2)

        # Find the search input
        search_input = find_element_multi(self.driver, [
            "input[data-role='search']",
            "input[class*='search']",
            "input[placeholder*='Search']",
            "input[placeholder*='symbol']",
            "input[class*='Search']",
        ], timeout=6)

        if not search_input:
            return f"Could not find search input on TradingView"

        search_input.clear()
        search_input.send_keys(symbol)
        self._pause(1.5)
        search_input.send_keys(Keys.RETURN)
        self._pause(2.5)
        return f"Opened symbol: {symbol}"

    def change_timeframe(self, timeframe: str) -> str:
        """Change timeframe: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 1D, 1W, 1M"""
        tf_map = {
            "1m":"1","3m":"3","5m":"5","15m":"15","30m":"30",
            "1h":"60","2h":"120","4h":"240","1D":"1D","1W":"1W","1M":"1M",
            "1min":"1","5min":"5","15min":"15","30min":"30",
            "1hour":"60","4hour":"240","4hr":"240",
            "daily":"1D","weekly":"1W","monthly":"1M",
        }
        shortcut_map = {
            "1":"1","3":"3","5":"5","15":"15","30":"30",
            "60":"60","240":"240","1D":"D","1W":"W","1M":"M",
        }
        tf_val    = tf_map.get(timeframe.strip(), timeframe.upper())
        shortcut  = shortcut_map.get(tf_val)

        # Try clicking the interval picker button
        iv_btn = find_element_multi(self.driver, [
            "#header-toolbar-intervals",
            "[data-name='interval-picker']",
            "[id*='interval']",
            "[class*='interval']",
        ], timeout=5)

        if iv_btn:
            selenium_click(self.driver, iv_btn)
            self._pause(1)
            # Find and click the specific timeframe option
            opt = find_element_multi(self.driver, [
                (By.XPATH, f"//*[@data-value='{tf_val}']"),
                (By.XPATH, f"//*[normalize-space(text())='{timeframe}']"),
                (By.XPATH, f"//*[normalize-space(text())='{tf_val}']"),
            ], timeout=5)
            if opt:
                selenium_click(self.driver, opt)
                self._pause(1)
                return f"Timeframe changed to: {timeframe}"

        # Keyboard shortcut fallback
        if shortcut:
            self.driver.find_element(By.TAG_NAME, "body").send_keys(shortcut)
            self._pause(1)
            return f"Timeframe set via shortcut: {timeframe}"

        return f"Could not change timeframe to: {timeframe}"

    # ─────────────────────────────────────────────────────────
    #  CHART DRAWING — Selenium handles ALL mouse actions
    #  No hardcoded pixel values anywhere.
    #  Positions are expressed as % of canvas size at runtime.
    # ─────────────────────────────────────────────────────────

    def _select_trend_line_tool(self) -> bool:
        """
        Activate the trend line drawing tool on the current page.
        Tries every known selector for TradingView, Bybit, and generic charting sites.
        Uses Selenium element clicks — no coordinates.
        Returns True if tool was activated, False otherwise.
        """
        # All known trend line tool selectors across charting platforms
        selectors = [
            # TradingView — primary selectors
            "[data-tool-name='LineToolTrendLine']",
            "[title='Trend Line']",
            "[title='Draw trend line']",
            "[aria-label='Trend Line']",
            "[aria-label='Draw trend line']",
            "[data-name='LineToolTrendLine']",
            # TradingView — toolbar button approach
            (By.XPATH, "//*[@data-tool-name='LineToolTrendLine']"),
            (By.XPATH, "//*[@title='Trend Line']"),
            (By.XPATH, "//button[@title='Trend Line']"),
            # Bybit — uses embedded TradingView toolbar
            "[class*='trend-line']",
            "[class*='trendLine']",
            "[data-id='line-tools-trend-line']",
            # Generic chart toolbar fallback
            (By.XPATH, "//*[contains(@class,'drawing') and contains(@title,'Trend')]"),
            (By.XPATH, "//*[contains(@class,'toolbar') and contains(@title,'Trend')]"),
        ]

        # First pass — try to find and click the button directly
        btn = find_element_multi(self.driver, selectors, timeout=5)
        if btn:
            selenium_click(self.driver, btn)
            self._pause(0.8)
            print("   ✅ Trend line tool activated via toolbar button")
            return True

        # Second pass — hover over left toolbar to reveal hidden buttons, then retry
        toolbar = find_element_multi(self.driver, [
            "[data-name='left-toolbar']",
            ".left-toolbar",
            "[class*='leftToolbar']",
            "[class*='drawing-toolbar']",
            "[class*='drawingToolbar']",
            "[id*='drawing-toolbar']",
        ], timeout=3)

        if toolbar:
            selenium_hover(self.driver, toolbar)
            self._pause(0.6)
            btn = find_element_multi(self.driver, selectors, timeout=4)
            if btn:
                selenium_click(self.driver, btn)
                self._pause(0.8)
                print("   ✅ Trend line tool activated after hovering toolbar")
                return True

        print("   ⚠️  Could not find trend line toolbar button — will draw directly on canvas")
        return False

    def draw_trend_line(self, direction: str = "up") -> str:
        """
        Draw a trend line on the chart.

        HOW IT WORKS:
        1. Selenium finds and clicks the trend line toolbar button (no coordinates)
        2. Selenium finds the largest canvas element on the page
        3. Selenium clicks two points on the canvas at percentage-based positions
           (e.g. 25% and 75% of canvas width) — no hardcoded pixel values
        4. Works on TradingView, Bybit, Binance, and any other charting website

        direction: 'up' = rising trend line, 'down' = falling trend line
        """
        try:
            # ── Step 1: Activate the trend line tool via Selenium element click ──
            self._select_trend_line_tool()
            self._pause(0.6)

            # ── Step 2: Find the main chart canvas using Selenium ─────────────
            canvas = self._get_best_canvas()
            if canvas is None:
                return "❌ Could not find a chart canvas on this page"

            w = canvas.size["width"]
            h = canvas.size["height"]
            print(f"   📐 Chart canvas: {w}×{h}px")

            # ── Step 3: Define start and end points as PERCENTAGES ────────────
            # These are proportional positions — Selenium calculates actual pixels
            if direction == "up":
                # Rising: start at bottom-left (25%, 72%), end at top-right (75%, 28%)
                start_x_pct, start_y_pct = 0.25, 0.72
                end_x_pct,   end_y_pct   = 0.75, 0.28
            else:
                # Falling: start at top-left (25%, 28%), end at bottom-right (75%, 72%)
                start_x_pct, start_y_pct = 0.25, 0.28
                end_x_pct,   end_y_pct   = 0.75, 0.72

            # ── Step 4: Selenium performs both canvas clicks ───────────────────
            # selenium_canvas_click converts % → runtime offset from canvas center
            print(f"   🖱️  Click 1 at ({start_x_pct*100:.0f}%, {start_y_pct*100:.0f}%) of canvas")
            ok1 = selenium_canvas_click(self.driver, canvas, start_x_pct, start_y_pct)
            if not ok1:
                return "❌ First canvas click failed"
            self._pause(0.8)

            # Re-fetch canvas in case DOM updated
            canvas = self._get_best_canvas()
            if canvas is None:
                return "❌ Lost canvas after first click"

            print(f"   🖱️  Click 2 at ({end_x_pct*100:.0f}%, {end_y_pct*100:.0f}%) of canvas")
            ok2 = selenium_canvas_click(self.driver, canvas, end_x_pct, end_y_pct)
            if not ok2:
                return "❌ Second canvas click failed"

            self._pause(1)
            # Deactivate drawing tool
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            self._pause(0.4)

            return f"✅ Trend line drawn ({direction}ward) — start: {start_x_pct*100:.0f}%/{start_y_pct*100:.0f}% → end: {end_x_pct*100:.0f}%/{end_y_pct*100:.0f}%"

        except Exception as e:
            return f"❌ draw_trend_line failed: {e}"

    def draw_horizontal_line(self) -> str:
        """Draw a horizontal line at the vertical midpoint of the chart canvas."""
        try:
            # Select the horizontal line tool
            selectors = [
                "[data-tool-name='LineToolHorzLine']",
                "[title='Horizontal Line']",
                "[aria-label='Horizontal Line']",
            ]
            btn = find_element_multi(self.driver, selectors, timeout=4)
            if btn:
                selenium_click(self.driver, btn)
                self._pause(0.6)

            canvas = self._get_best_canvas()
            if not canvas:
                return "❌ No chart canvas found"

            # Single click at vertical midpoint, left-center area
            selenium_canvas_click(self.driver, canvas, 0.4, 0.5)
            self._pause(1)
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return "✅ Horizontal line drawn"
        except Exception as e:
            return f"❌ draw_horizontal_line failed: {e}"

    def draw_vertical_line(self) -> str:
        """Draw a vertical line at the horizontal midpoint of the chart canvas."""
        try:
            selectors = [
                "[data-tool-name='LineToolVertLine']",
                "[title='Vertical Line']",
                "[aria-label='Vertical Line']",
            ]
            btn = find_element_multi(self.driver, selectors, timeout=4)
            if btn:
                selenium_click(self.driver, btn)
                self._pause(0.6)

            canvas = self._get_best_canvas()
            if not canvas:
                return "❌ No chart canvas found"

            selenium_canvas_click(self.driver, canvas, 0.5, 0.4)
            self._pause(1)
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return "✅ Vertical line drawn"
        except Exception as e:
            return f"❌ draw_vertical_line failed: {e}"

    def draw_rectangle(self) -> str:
        """Draw a rectangle on the chart canvas using two corner clicks."""
        try:
            selectors = [
                "[data-tool-name='LineToolRectangle']",
                "[title='Rectangle']",
                "[aria-label='Rectangle']",
            ]
            btn = find_element_multi(self.driver, selectors, timeout=4)
            if btn:
                selenium_click(self.driver, btn)
                self._pause(0.6)

            canvas = self._get_best_canvas()
            if not canvas:
                return "❌ No chart canvas found"

            # Top-left corner
            selenium_canvas_click(self.driver, canvas, 0.30, 0.30)
            self._pause(0.7)
            canvas = self._get_best_canvas()
            # Bottom-right corner
            selenium_canvas_click(self.driver, canvas, 0.70, 0.70)
            self._pause(1)
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return "✅ Rectangle drawn"
        except Exception as e:
            return f"❌ draw_rectangle failed: {e}"

    def draw_fibonacci(self) -> str:
        """Draw a Fibonacci retracement on the chart canvas."""
        try:
            selectors = [
                "[data-tool-name='LineToolFibRetracement']",
                "[title*='Fibonacci']",
                "[aria-label*='Fibonacci']",
            ]
            btn = find_element_multi(self.driver, selectors, timeout=4)
            if btn:
                selenium_click(self.driver, btn)
                self._pause(0.6)

            canvas = self._get_best_canvas()
            if not canvas:
                return "❌ No chart canvas found"

            # Swing low to swing high
            selenium_canvas_click(self.driver, canvas, 0.25, 0.75)
            self._pause(0.7)
            canvas = self._get_best_canvas()
            selenium_canvas_click(self.driver, canvas, 0.75, 0.25)
            self._pause(1)
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return "✅ Fibonacci retracement drawn"
        except Exception as e:
            return f"❌ draw_fibonacci failed: {e}"

    def select_drawing_tool(self, tool: str) -> str:
        """Select a drawing tool by name: trend_line, horizontal_line, vertical_line, rectangle, fibonacci, text"""
        tool_selectors = {
            "trend_line": [
                "[data-tool-name='LineToolTrendLine']",
                "[title='Trend Line']", "[aria-label='Trend Line']",
            ],
            "horizontal_line": [
                "[data-tool-name='LineToolHorzLine']",
                "[title='Horizontal Line']", "[aria-label='Horizontal Line']",
            ],
            "vertical_line": [
                "[data-tool-name='LineToolVertLine']",
                "[title='Vertical Line']", "[aria-label='Vertical Line']",
            ],
            "rectangle": [
                "[data-tool-name='LineToolRectangle']",
                "[title='Rectangle']", "[aria-label='Rectangle']",
            ],
            "fibonacci": [
                "[data-tool-name='LineToolFibRetracement']",
                "[title*='Fibonacci']", "[aria-label*='Fibonacci']",
            ],
            "text": [
                "[data-tool-name='LineToolText']",
                "[title='Text']", "[aria-label='Text']",
            ],
        }
        sels = tool_selectors.get(tool.lower())
        if not sels:
            return f"Unknown tool: {tool}"
        btn = find_element_multi(self.driver, sels, timeout=5)
        if btn:
            selenium_click(self.driver, btn)
            self._pause(0.8)
            return f"Drawing tool selected: {tool}"
        return f"Could not find drawing tool: {tool}"

    def change_chart_type(self, chart_type: str = "candles") -> str:
        """Change chart type: candles, bars, line, area, heikin_ashi, hollow_candles"""
        type_map = {
            "candles":"0","candlestick":"0","bars":"1","bar":"1",
            "line":"2","area":"3","heikin_ashi":"8","heikinashi":"8","hollow_candles":"9",
        }
        btn = find_element_multi(self.driver, [
            "#header-toolbar-chart-type",
            "[data-name='chart-type-menu']",
            "[id*='chart-type']",
        ], timeout=5)
        if not btn:
            return "Could not find chart type button"
        selenium_click(self.driver, btn)
        self._pause(1)
        val = type_map.get(chart_type.lower().replace(" ", "_"), "0")
        opt = find_element_multi(self.driver, [
            (By.XPATH, f"//*[@data-value='{val}']"),
            (By.XPATH, f"//*[contains(translate(@title,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'{chart_type.lower()}')]"),
        ], timeout=5)
        if opt:
            selenium_click(self.driver, opt)
            self._pause(1)
            return f"Chart type: {chart_type}"
        return f"Could not find chart type option: {chart_type}"

    def add_indicator(self, indicator_name: str) -> str:
        """Add a technical indicator: RSI, MACD, EMA, SMA, Bollinger Bands, Volume"""
        btn = find_element_multi(self.driver, [
            "#header-toolbar-indicators",
            "[data-name='indicators-dialog-button']",
            "[id*='indicators']",
            (By.XPATH, "//*[contains(@title,'Indicators')]"),
        ], timeout=5)
        if not btn:
            return "Could not find indicators button"
        selenium_click(self.driver, btn)
        self._pause(1.5)
        inp = find_element_multi(self.driver, [
            "input[data-role='search']",
            "input[class*='search']",
            "input[placeholder*='Search']",
            "input[placeholder*='indicator']",
        ], timeout=6)
        if not inp:
            return "Could not find indicator search input"
        inp.send_keys(indicator_name)
        self._pause(1.5)
        first = find_element_multi(self.driver, [
            "[class*='listItem']",
            "[class*='item-']",
            "[class*='cell-']",
            "[class*='result']",
        ], timeout=5)
        if first:
            selenium_click(self.driver, first)
            self._pause(1)
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            return f"Indicator added: {indicator_name}"
        return f"Could not add indicator: {indicator_name}"

    def zoom(self, direction: str = "in", times: int = 3) -> str:
        """Zoom chart in or out using keyboard shortcut."""
        key  = "+" if direction == "in" else "-"
        body = self.driver.find_element(By.TAG_NAME, "body")
        for _ in range(times):
            body.send_keys(key)
            self._pause(0.2)
        return f"Zoomed {direction} ×{times}"

    def undo(self) -> str:
        """Undo last action (Ctrl+Z)."""
        self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.CONTROL + "z")
        self._pause(0.5)
        return "Undone last action"

    def clear_all_drawings(self) -> str:
        """Clear all drawings from the chart."""
        canvas = self._get_best_canvas()
        if not canvas:
            return "No canvas found"
        selenium_right_click(self.driver, canvas)
        self._pause(1)
        btn = find_element_multi(self.driver, [
            (By.XPATH, "//*[contains(text(),'Remove All')]"),
            (By.XPATH, "//*[contains(text(),'Clear all')]"),
            (By.XPATH, "//*[contains(text(),'Delete all')]"),
        ], timeout=4)
        if btn:
            selenium_click(self.driver, btn)
            self._pause(1)
            return "All drawings cleared"
        return "Could not find 'Remove All' option"

    def close(self):
        self.driver.quit()


# ═════════════════════════════════════════════════════════════
#  AI BRAIN
# ═════════════════════════════════════════════════════════════

class AIBrain:

    TOOLS = [
        {
            "type": "function",
            "function": {
                "name": "navigate_to_url",
                "description": "Go to any URL in the browser",
                "parameters": {"type":"object","properties":{"url":{"type":"string"}},"required":["url"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "open_website",
                "description": "Open a well-known website by name: tradingview, bybit, binance, google, coinmarketcap, coingecko",
                "parameters": {"type":"object","properties":{"site":{"type":"string","enum":["tradingview","bybit","binance","google","coinmarketcap","coingecko"]}},"required":["site"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "open_bybit",
                "description": "Open Bybit exchange and go to BTCUSDT chart",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "open_bybit_chart",
                "description": "Open a specific symbol chart on Bybit. Use for: 'open bybit btc chart', 'bybit btcusdt', 'open btc usd chart on bybit', 'open bybit market chart'",
                "parameters": {"type":"object","properties":{"symbol":{"type":"string","description":"Symbol e.g. BTCUSDT, ETHUSDT, BTC, ETH. Default: BTCUSDT"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "open_tradingview",
                "description": "Open TradingView charting platform",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "open_symbol",
                "description": "Search and open a symbol on TradingView: BTCUSDT, ETHUSDT, EURUSD, AAPL, etc.",
                "parameters": {"type":"object","properties":{"symbol":{"type":"string"}},"required":["symbol"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_google",
                "description": "Search Google",
                "parameters": {"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "click_element",
                "description": "Click any element on the page by CSS selector or visible text. Selenium handles the mouse movement.",
                "parameters": {"type":"object","properties":{"css_selector":{"type":"string"},"text":{"type":"string"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "hover_element",
                "description": "Hover the mouse over an element. Selenium uses move_to_element internally.",
                "parameters": {"type":"object","properties":{"css_selector":{"type":"string"},"text":{"type":"string"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "right_click_element",
                "description": "Right-click any element using Selenium context_click",
                "parameters": {"type":"object","properties":{"css_selector":{"type":"string"},"text":{"type":"string"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "double_click_element",
                "description": "Double-click any element using Selenium double_click",
                "parameters": {"type":"object","properties":{"css_selector":{"type":"string"},"text":{"type":"string"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "type_text",
                "description": "Type text into an input field",
                "parameters": {"type":"object","properties":{"text":{"type":"string"},"css_selector":{"type":"string"}},"required":["text"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "press_key",
                "description": "Press a keyboard key: enter, escape, tab, ctrl+z, ctrl+a, up, down",
                "parameters": {"type":"object","properties":{"key":{"type":"string"}},"required":["key"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "scroll_page",
                "description": "Scroll the page up or down",
                "parameters": {"type":"object","properties":{"direction":{"type":"string","enum":["up","down"]},"amount":{"type":"integer"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "draw_trend_line",
                "description": "Draw a trend line on ANY chart (TradingView, Bybit, Binance, any charting site). Selenium clicks the toolbar button then clicks on the canvas at calculated positions. Use for: 'draw a trend line', 'draw trend line', 'add a trend line', 'draw uptrend', 'draw downtrend'.",
                "parameters": {"type":"object","properties":{"direction":{"type":"string","enum":["up","down"],"description":"'up' = rising line, 'down' = falling line. Default: up"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "draw_horizontal_line",
                "description": "Draw a horizontal line on the chart",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "draw_vertical_line",
                "description": "Draw a vertical line on the chart",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "draw_rectangle",
                "description": "Draw a rectangle on the chart",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "draw_fibonacci",
                "description": "Draw a Fibonacci retracement on the chart",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "select_drawing_tool",
                "description": "Select a drawing tool from the chart toolbar",
                "parameters": {"type":"object","properties":{"tool":{"type":"string","enum":["trend_line","horizontal_line","vertical_line","rectangle","fibonacci","text"]}},"required":["tool"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "change_timeframe",
                "description": "Change chart timeframe: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 1D, 1W, 1M",
                "parameters": {"type":"object","properties":{"timeframe":{"type":"string","enum":["1m","3m","5m","15m","30m","1h","2h","4h","1D","1W","1M"]}},"required":["timeframe"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "change_chart_type",
                "description": "Change chart type: candles, bars, line, area, heikin_ashi, hollow_candles",
                "parameters": {"type":"object","properties":{"chart_type":{"type":"string","enum":["candles","bars","line","area","heikin_ashi","hollow_candles"]}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "add_indicator",
                "description": "Add indicator to TradingView chart: RSI, MACD, EMA, SMA, Bollinger Bands, Volume",
                "parameters": {"type":"object","properties":{"indicator_name":{"type":"string"}},"required":["indicator_name"]}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "zoom",
                "description": "Zoom chart in or out",
                "parameters": {"type":"object","properties":{"direction":{"type":"string","enum":["in","out"]},"times":{"type":"integer"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "take_screenshot",
                "description": "Take a screenshot",
                "parameters": {"type":"object","properties":{"filename":{"type":"string"}}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_page_text",
                "description": "Read visible text from current page",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_current_url",
                "description": "Get current page URL",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "go_back",
                "description": "Go back in browser history",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "refresh_page",
                "description": "Refresh the current page",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "undo",
                "description": "Undo last action",
                "parameters": {"type":"object","properties":{}}
            }
        },
        {
            "type": "function",
            "function": {
                "name": "clear_all_drawings",
                "description": "Remove all drawings from the chart",
                "parameters": {"type":"object","properties":{}}
            }
        },
    ]

    SYSTEM_PROMPT = """You are an expert AI browser automation assistant.
You control a real web browser. ALWAYS call tools — never just describe what you would do.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
COMMAND → TOOL MAPPING (follow exactly):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"open bybit" / "go to bybit" / "open bybit market chart"
  → open_bybit_chart(symbol="BTCUSDT")

"open btc chart on bybit" / "bybit btcusdt" / "open btc usd chart on bybit"
  → open_bybit_chart(symbol="BTCUSDT")

"open btc chart" / "open bitcoin chart" / "open market chart" (no site specified)
  → open_bybit_chart(symbol="BTCUSDT")

"open tradingview" / "btc on tradingview"
  → open_tradingview() THEN open_symbol(symbol="BTCUSDT")

"draw a trend line" / "draw trend line" / "add a trend line"
  → draw_trend_line(direction="up")

"draw downtrend" / "falling trend"
  → draw_trend_line(direction="down")

"open btc usd chart on bybit and draw a trend line"
  → open_bybit_chart(symbol="BTCUSDT") THEN draw_trend_line(direction="up")

"add RSI" / "add MACD"
  → add_indicator(indicator_name="RSI")

"4 hour" / "4h timeframe"
  → change_timeframe(timeframe="4h")

"screenshot" / "take a screenshot"
  → take_screenshot()

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SYMBOLS: BTC/bitcoin → BTCUSDT | ETH/ethereum → ETHUSDT | SOL → SOLUSDT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULES:
- Call ALL required tools in sequence for multi-step tasks
- Never ask for clarification — act immediately
- After completing, briefly confirm what was done
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

    def __init__(self, bot: UniversalBot):
        self.bot     = bot
        self.client  = GeminiClient(model=GEMINI_MODEL)
        self.history = []
        print(f"🧠 AI Brain ready — Model: {LM_STUDIO_MODEL}")

    def _run_tool(self, name: str, inp: dict) -> str:
        fn = getattr(self.bot, name, None)
        if fn is None:
            return f"ERROR: unknown tool '{name}'"
        try:
            r = fn(**inp)
            return r if isinstance(r, str) else str(r)
        except Exception as e:
            return f"ERROR in '{name}': {e}"

    def think_and_act(self, msg: str) -> str:
        print(f"\n🤔 Processing: '{msg}'")
        self.history.append({"role": "user", "content": msg})
        final_text = ""

        for _ in range(12):  # max 12 tool call rounds
            response_text = self.client.generate_from_messages(
                [{"role":"system","content":self.SYSTEM_PROMPT}] + self.history,
                temperature=0.2,
            )
            message = type("GeminiMessage", (), {"content": response_text, "tool_calls": None})()
            results = []

            if hasattr(message, "content") and message.content:
                final_text = message.content
                print(f"\n💬 AI: {final_text}")

            if hasattr(message, "tool_calls") and message.tool_calls:
                for tc in message.tool_calls:
                    try: inp = json.loads(tc.function.arguments)
                    except: inp = {}
                    print(f"\n⚡ {tc.function.name}({json.dumps(inp)})")
                    result = self._run_tool(tc.function.name, inp)
                    print(f"   ↳ {result}")
                    results.append({"tool_call_id": tc.id, "role": "tool", "content": result})

            entry = {"role":"assistant","content": message.content or ""}
            if hasattr(message, "tool_calls") and message.tool_calls:
                entry["tool_calls"] = [
                    {"id":tc.id,"type":"function","function":{"name":tc.function.name,"arguments":tc.function.arguments}}
                    for tc in message.tool_calls
                ]
            self.history.append(entry)
            if results:
                self.history.extend(results)

            if not (hasattr(message, "tool_calls") and message.tool_calls):
                break

        return final_text or "✅ Done."


# ═════════════════════════════════════════════════════════════
#  MAIN
# ═════════════════════════════════════════════════════════════

def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║   🤖 Universal AI Browser Bot — Multi-Browser Edition        ║
╠══════════════════════════════════════════════════════════════╣
║  Browsers : Chrome ✅  Edge ✅  Firefox ✅                   ║
║  Platforms: TradingView ✅  Bybit ✅  Any website ✅         ║
║  Mouse    : Selenium handles ALL clicks & drawing ✅         ║
║                                                              ║
║  Try:                                                        ║
║  > open bybit btc chart                                      ║
║  > open btc usd chart on bybit and draw a trend line         ║
║  > open bybit market chart                                   ║
║  > open bitcoin on tradingview                               ║
║  > draw a trend line                                         ║
║  > draw a falling trend line                                 ║
║  > add RSI indicator                                         ║
║  > switch to 4 hour timeframe                                ║
║  > take a screenshot                                         ║
║                                                              ║
║  Type 'quit' to exit                                         ║
╚══════════════════════════════════════════════════════════════╝
    """)

    # Verify LM Studio
    try:
        r = requests.get(
            f"{LM_STUDIO_API_URL}/models",
            headers={"Authorization": f"Bearer {LM_STUDIO_API_KEY}"},
            timeout=5
        )
        if r.status_code != 200:
            print(f"❌ LM Studio not responding. Make sure it's running at {LM_STUDIO_API_URL}")
            return
        print(f"✅ LM Studio connected. Model: {LM_STUDIO_MODEL}")
    except Exception as e:
        print(f"❌ Cannot reach LM Studio: {e}")
        return

    # Launch bot
    try:
        bot = UniversalBot(headless=HEADLESS_MODE, preferred_browser=PREFERRED_BROWSER)
    except RuntimeError as e:
        print(str(e))
        return

    brain = AIBrain(bot)
    print("\n✅ Ready! Type your command:\n")

    try:
        while True:
            try:
                user_input = input("You > ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not user_input:
                continue
            if user_input.lower() in ["quit","exit","bye","close","q"]:
                print("👋 Goodbye!")
                break
            brain.think_and_act(user_input)
            print()
    finally:
        bot.close()


if __name__ == "__main__":
    main()
