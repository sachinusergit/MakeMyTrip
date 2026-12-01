import time
from appium.webdriver.common.appiumby import AppiumBy
from utils.waits import click, type_text, exists, wait_visible, screen_labels, screen_text_entries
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
            self.await_label_gone('explore offers', 1.5)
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
                        self.await_label_gone(text.lower(), 1.0)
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
                    time.sleep(0.2)
                    return True
            except Exception:
                continue
        return False
    def capture_text_entries(self):
        return screen_text_entries(self.driver)

    def labels_lower(self):
        return {k.strip().lower() for k in screen_labels(self.driver)}

    def await_labels_change(self, before, timeout=2.0):
        before_keys = set(before) if isinstance(before, (set, frozenset)) else {
            str(k).strip().lower() for k in before}
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.labels_lower() != before_keys:
                return True
            time.sleep(0.1)
        return False

    def await_label(self, term, timeout=3.0):
        term = term.lower()
        deadline = time.time() + timeout
        while time.time() < deadline:
            if any(term in k for k in self.labels_lower()):
                return True
            time.sleep(0.1)
        return False

    def await_label_gone(self, term, timeout=3.0):
        term = term.lower()
        deadline = time.time() + timeout
        while time.time() < deadline:
            if not any(term in k for k in self.labels_lower()):
                return True
            time.sleep(0.1)
        return False

    def store_details(self, path, title, entries, append=True):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            lines = [f'{title} - {time.strftime("%Y-%m-%d %H:%M:%S")}', '=' * 60]
            lines += [f'[{y:>5},{x:>4}] {t}' for y, x, t in entries]
            mode = 'a' if append and path.exists() else 'w'
            with open(path, mode, encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n\n')
            log.info('DETAILS stored: %s (%s elements)', path, len(entries))
            return True
        except Exception as e:
            log.warning('Store details failed (%s): %s', path, e)
            return False

    def recover_error_state(self):
        by = (AppiumBy.ANDROID_UIAUTOMATOR,
              'new UiSelector().textMatches("(?i)^(retry|try again|refresh page|refresh)$")')
        if self.exists(by, 1):
            self.click(by)
            log.info('Recovered page via retry/refresh label')
            self.await_label_gone('retry', 1.5)
            return True
        by = (AppiumBy.ANDROID_UIAUTOMATOR,
              'new UiSelector().descriptionMatches("(?i)^(retry|try again|refresh|refresh page)$")')
        if self.exists(by, 0.5):
            self.click(by)
            log.info('Recovered page via retry/refresh description')
            self.await_label_gone('retry', 1.5)
            return True
        for rid in ('com.makemytrip:id/retry_button', 'com.makemytrip:id/btn_retry',
                    'com.makemytrip:id/retry', 'com.makemytrip:id/iv_refresh'):
            by = (AppiumBy.ID, rid)
            if self.exists(by, 0.5):
                self.click(by)
                log.info('Recovered page via %s', rid)
                self.await_label_gone('retry', 1.5)
                return True
        return False

    def type(self, by, value): type_text(self.driver, by, value, self.cfg.get('explicit_wait',20))
    def visible(self, by, timeout=None):
        return wait_visible(self.driver, by, timeout or self.cfg.get('explicit_wait', 20))
    def exists(self, by, timeout=5): return exists(self.driver, by, timeout)
    def back(self): self.driver.back()
