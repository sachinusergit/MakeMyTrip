import time
from appium.webdriver.common.appiumby import AppiumBy
from utils.waits import click, type_text, exists, wait_visible
from utils.config import load_config
from locators.locators import get_locators
from utils.logger import get_logger

log = get_logger()

class BasePage:
    DISMISS_TEXTS = ('Not now', 'No thanks', 'Maybe later', 'Skip', 'Got it', 'Close', 'CLOSE')

    def __init__(self, driver):
        self.driver = driver
        self.cfg = load_config()
        self.L = get_locators(self.cfg['platform'])

    def dismiss_popups(self, include_generic=True, max_rounds=4):
        if self.cfg['platform'] == 'ios':
            return
        for _ in range(max_rounds):
            if not self._dismiss_promo_overlay():
                break
        if include_generic:
            for _ in range(2):
                if not self._click_safe_dismiss():
                    break

    def _dismiss_promo_overlay(self):
        found = False
        for name in ('PROMO_EXPLORE', 'PROMO_HERO'):
            by = getattr(self.L, name, None)
            if not by:
                continue
            try:
                if self.driver.find_elements(*by):
                    found = True
                    break
            except Exception:
                continue
        if not found:
            return False
        try:
            size = self.driver.get_window_size()
            self.driver.tap([(int(size['width'] * 0.5), int(size['height'] * 0.18))], 100)
            log.info('Dismissed promo overlay')
            time.sleep(1)
            return True
        except Exception as e:
            log.warning('Promo overlay dismissal failed: %s', e)
            return False

    def _click_safe_dismiss(self):
        for text in self.DISMISS_TEXTS:
            try:
                elements = self.driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{text}")')
            except Exception:
                continue
            for el in elements:
                try:
                    if el.is_displayed():
                        el.click()
                        log.info('Dismissed popup via "%s"', text)
                        time.sleep(0.6)
                        return True
                except Exception:
                    continue
        return False

    def click(self, by):
        self.dismiss_popups(include_generic=False)
        click(self.driver, by, self.cfg.get('explicit_wait', 20))

    def click_in_app_close(self, wait=1):
        candidates = (
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionMatches("(?i)^(close|close sheet|dismiss)$")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("(?i)^(close|got it|ok|skip)$")'),
            (AppiumBy.ID, 'com.makemytrip:id/cross_button'),
            (AppiumBy.ID, 'com.makemytrip:id/iv_close'),
            (AppiumBy.ID, 'com.makemytrip:id/btn_close'),
        )
        for by in candidates:
            try:
                if self.exists(by, wait):
                    self.click(by)
                    time.sleep(0.8)
                    return True
            except Exception:
                continue
        return False
    def type(self, by, value): type_text(self.driver, by, value, self.cfg.get('explicit_wait',20))
    def visible(self, by): return wait_visible(self.driver, by, self.cfg.get('explicit_wait',20))
    def exists(self, by, timeout=5): return exists(self.driver, by, timeout)
    def back(self): self.driver.back()
