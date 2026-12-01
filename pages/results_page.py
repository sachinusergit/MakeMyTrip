import time
from appium.webdriver.common.appiumby import AppiumBy
from pages.base_page import BasePage
from utils.logger import get_logger
from utils.waits import swipe

log = get_logger()

class ResultsPage(BasePage):
    NO_FLIGHTS = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("(?i).*no flights.*")')
    ERROR_TEXTS = ('Something went wrong', 'temporary technical error')

    def has_results(self, timeout=90):
        deadline = time.time() + timeout
        refreshes = 0
        while time.time() < deadline:
            try:
                if self.driver.find_elements(*self.L.BOOK):
                    return True
            except Exception:
                pass
            try:
                if self.driver.find_elements(*self.NO_FLIGHTS):
                    return False
            except Exception:
                pass
            if self._has_error_state():
                if refreshes < 2 and self.click_in_app_refresh():
                    refreshes += 1
                    deadline = max(deadline, time.time() + 60)
                    continue
                return False
            time.sleep(0.2)
        return False

    def _has_error_state(self):
        for text in self.ERROR_TEXTS:
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{text}")')
            try:
                if self.driver.find_elements(*by):
                    return True
            except Exception:
                continue
        return False

    def click_in_app_refresh(self):
        for label in ('Refresh Page', 'REFRESH', 'Retry', 'TRY AGAIN'):
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{label}")')
            try:
                if self.exists(by, 1):
                    self.click(by)
                    log.info('Tapped in-app "%s"', label)
                    self.await_label_gone('retry', 2)
                    return True
            except Exception:
                continue
        return False

    def return_to_search_form(self):
        if self.exists(self.L.SEARCH_BUTTON, 1):
            return
        for attempt in range(6):
            self.dismiss_popups()
            self.recover_error_state()
            if self.exists(self.L.SEARCH_BUTTON, 1):
                return
            for label in ('MODIFY SEARCH', 'Modify Search', 'MODIFY', 'CHANGE SEARCH', 'Change Search'):
                by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{label}")')
                if self.exists(by, 1):
                    self.click(by)
                    if self._await_search_form(6):
                        return
            for desc in ('Back', 'Navigate up', 'back'):
                by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().descriptionMatches("(?i)^{desc}$")')
                if self.exists(by, 1):
                    self.click(by)
                    if self._await_search_form(5):
                        return
            for rid in ('com.makemytrip:id/back_button_new', 'com.makemytrip:id/tv_left_button',
                        'com.makemytrip:id/iv_back', 'com.makemytrip:id/back_button'):
                by = (AppiumBy.ID, rid)
                if self.exists(by, 1):
                    self.click(by)
                    if self._await_search_form(5):
                        return
            self.click_in_app_close(wait=1)
            if self._await_search_form(3):
                return
            log.warning('Return-to-search attempt %d did not reach search form', attempt + 1)
        if self.exists(self.L.SEARCH_BUTTON, 2):
            return
        raise AssertionError('Could not return to flight search form via in-app controls')

    def _await_search_form(self, timeout=15):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.exists(self.L.SEARCH_BUTTON, 1):
                return True
            self.recover_error_state()
            time.sleep(0.1)
        return self.exists(self.L.SEARCH_BUTTON, 1)

    def explore_results(self):
        size = self.driver.get_window_size()
        x = int(size['width'] / 2)
        before = self.labels_lower()
        swipe(self.driver, x, int(size['height'] * 0.75), x, int(size['height'] * 0.35))
        self.await_labels_change(before, 2)
        by_return = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("RETURN")')
        if self.exists(by_return, 3):
            before = self.labels_lower()
            self.click(by_return)
            self.await_labels_change(before, 2)
        before = self.labels_lower()
        swipe(self.driver, int(size['width'] * 0.85), int(size['height'] * 0.55), int(size['width'] * 0.2), int(size['height'] * 0.55))
        self.await_labels_change(before, 2)

    def open_view_experience(self):
        cta = getattr(self.L, 'VIEW_EXPERIENCE_CTA', None)
        if cta and self.exists(cta, 3):
            self.click(cta)
        else:
            self.click(self.L.VIEW_EXPERIENCE)

    def tour_view_experience(self):
        size = self.driver.get_window_size()
        x = int(size['width'] / 2)
        before = self.labels_lower()
        swipe(self.driver, x, int(size['height'] * 0.78), x, int(size['height'] * 0.28))
        self.await_labels_change(before, 2)
        for label in ('ALL', 'CABIN SEATING', 'MEALS'):
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{label}")')
            if self.exists(by, 3):
                before = self.labels_lower()
                self.click(by)
                self.await_labels_change(before, 1.5)
            else:
                log.warning('Experience tab "%s" not found', label)

    def close_view_experience(self):
        header = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Flight Experience")')
        candidates = (
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description("Back")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionMatches("(?i)^navigate up$")'),
            (AppiumBy.ID, 'com.makemytrip:id/back_button'),
            (AppiumBy.ID, 'com.makemytrip:id/back_button_new'),
            (AppiumBy.ID, 'com.makemytrip:id/iv_back'),
        )
        for _ in range(4):
            if not self.exists(header, 0.5):
                return True
            clicked = False
            for by in candidates:
                try:
                    if self.exists(by, 1):
                        self.click(by)
                        clicked = True
                        break
                except Exception:
                    continue
            if not clicked:
                self.click_in_app_close(wait=1)
            self.await_label_gone('flight experience', 2)
        if self.exists(header, 0.5):
            log.warning('Still on Flight Experience screen after in-app back attempts')
            return False
        return True

    def book_first(self):
        self.click(self.L.BOOK)
