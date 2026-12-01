import re
import time
from pathlib import Path

from pages.base_page import BasePage
from appium.webdriver.common.appiumby import AppiumBy
from utils.logger import get_logger
from utils.waits import swipe

log = get_logger()

ROOT = Path(__file__).resolve().parents[1]
FARE_DETAILS = ROOT / 'reports' / 'fare_details.txt'

class BookingPage(BasePage):
    VIEW_DETAILS = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("(?i)^view flight details$")')
    HIDE_DETAILS = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("(?i)^hide flight details$")')
    EXPANDED_MARKERS = (
        'complimentary beverages', 'usb available', 'streaming entertainment',
        'layover', 'change of terminal', 'change of terminals', 'cabin class',
    )

    def verify_flight_details_toggle(self):
        self._open_flight_details()
        self._collapse_flight_details()
        self._open_flight_details()

    def _details_state(self):
        try:
            src = (self.driver.page_source or '').lower()
        except Exception:
            src = ''
        if 'hide flight details' in src:
            return 'expanded'
        if 'view flight details' in src:
            return 'collapsed'
        if any(m in src for m in self.EXPANDED_MARKERS):
            return 'expanded'
        return 'unknown'

    def _wait_details_state(self, expected, timeout=6):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._details_state() == expected:
                return True
            time.sleep(0.15)
        return self._details_state() == expected

    def _tap_toggle(self, by):
        size = self.driver.get_window_size()
        min_y, max_y = int(size['height'] * 0.10), int(size['height'] * 0.72)
        try:
            elements = self.driver.find_elements(*by)
        except Exception:
            return False
        for el in elements:
            try:
                r = el.rect
                cx = r['x'] + r['width'] // 2
                cy = r['y'] + r['height'] // 2
                if r['height'] > 0 and r['width'] > 0 and min_y <= cy <= max_y and 0 <= cx < size['width']:
                    self.driver.tap([(cx, cy)], 100)
                    return True
            except Exception:
                continue
        return False

    def _open_flight_details(self):
        for _ in range(6):
            if self._details_state() == 'expanded':
                return
            if not self._tap_toggle(self.HIDE_DETAILS) and not self._tap_toggle(self.VIEW_DETAILS):
                self._sheet_swipe_down()
                continue
            if self._wait_details_state('expanded', 5):
                return
            self._sheet_swipe_down()
        raise AssertionError('Flight details did not expand')

    def _collapse_flight_details(self):
        for _ in range(6):
            if self._details_state() == 'collapsed':
                return
            if not self._tap_toggle(self.HIDE_DETAILS) and not self._tap_toggle(self.VIEW_DETAILS):
                self._sheet_swipe_up()
                continue
            if self._wait_details_state('collapsed', 5):
                return
            self._sheet_swipe_up()
        raise AssertionError('Flight details did not collapse')

    def select_premium_flex_onward_return(self):
        self._select_fare_option('Premium Flex', required=True)
        self._tap_text('RETURN')
        if not self._select_fare_option('Premium Flex', required=False):
            log.warning('RETURN: Premium Flex not found/tappable; selecting Premium Value')
            self._select_fare_option('Premium Value', required=True)

    def _select_fare_option(self, label, required=True):
        text_by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text(\"{label}\")')
        before = self._footer_total()
        for attempt in range(12):
            target = None
            for el in self.driver.find_elements(*text_by):
                try:
                    r = el.rect
                    if r['height'] > 0 and 280 < r['y'] < 1220:
                        target = r
                        break
                except Exception:
                    continue
            if not target:
                if attempt < 6:
                    self._sheet_swipe_up()
                else:
                    self._sheet_swipe_down()
                self.await_labels_change([], 0.8)
                continue
            tap_x, tap_y = target['x'] + target['width'] // 2, target['y'] + target['height'] // 2
            for rb in self.driver.find_elements(AppiumBy.CLASS_NAME, 'android.widget.RadioButton'):
                try:
                    rr = rb.rect
                    if rr['height'] > 0 and abs(rr['y'] + rr['height'] // 2 - tap_y) < 60 and rr['x'] < target['x']:
                        tap_x, tap_y = rr['x'] + rr['width'] // 2, rr['y'] + rr['height'] // 2
                        break
                except Exception:
                    continue
            try:
                self.driver.tap([(tap_x, tap_y)], 100)
            except Exception as e:
                log.warning('%s tap failed: %s', label, e)
                continue
            deadline = time.time() + 2.5
            after = self._footer_total()
            while after == before and time.time() < deadline:
                time.sleep(0.1)
                after = self._footer_total()
            if before is None or after is None or after > before:
                log.info('FARE: selected %s (attempt %s)', label, attempt + 1)
                return True
            if after == before:
                log.info('FARE: %s tap gave no total change (attempt %s); retrying', label, attempt + 1)
                before = after
                continue
            before = after
        if required:
            raise AssertionError(f'{label} not selected (not found/tappable)')
        log.warning('FARE: %s not found/tappable', label)
        return False

    def _sheet_swipe_up(self):
        self._sheet_swipe(up=True)

    def _sheet_swipe_down(self):
        self._sheet_swipe(up=False)

    def _sheet_swipe(self, up):
        scrollables = self.driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().scrollable(true)')
        target = None
        for el in scrollables:
            try:
                r = el.rect
            except Exception:
                continue
            if r['height'] > 400 and r['y'] >= 80 and r['y'] + r['height'] <= 1450:
                target = r
                break
        if target:
            x = target['x'] + target['width'] // 2
            top = target['y'] + int(target['height'] * 0.25)
            bottom = target['y'] + int(target['height'] * 0.78)
        else:
            size = self.driver.get_window_size()
            x = size['width'] // 2
            top = int(size['height'] * 0.38)
            bottom = int(size['height'] * 0.72)
        if up:
            swipe(self.driver, x, bottom, x, top)
        else:
            swipe(self.driver, x, top, x, bottom)

    def _footer_total(self):
        try:
            src = self.driver.page_source
        except Exception:
            return None
        nums = []
        for m in re.finditer(r'text="([^"]*)"', src):
            t = m.group(1)
            if '₹' in t or '&#8377;' in t:
                digits = re.sub(r'[^\d]', '', t)
                if digits:
                    nums.append(int(digits))
        return max(nums) if nums else None

    def _tap_text(self, text):
        by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{text}")')
        el = self.visible(by)
        rect = el.rect
        before = self.labels_lower()
        self.driver.tap([(rect['x'] + rect['width'] // 2, rect['y'] + rect['height'] // 2)], 100)
        self.await_labels_change(before, 2)

    def continue_next(self):
        el = self._await_continue(45)
        if el is None:
            self._dump_debug_source('continue_missing')
            raise AssertionError('CONTINUE not visible (page did not load and retry failed)')
        rect = el.rect
        size = self.driver.get_window_size()
        before = self.labels_lower()
        if rect['height'] >= 40 and rect['y'] + rect['height'] <= size['height'] - 8:
            el.click()
        else:
            self.driver.tap([(int(size['width'] * 0.78), int(size['height'] * 0.94))], 100)
        self.await_labels_change(before, 2)
        self.recover_error_state()

    def _await_continue(self, timeout=45):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                for e in self.driver.find_elements(*self.L.CONTINUE):
                    if e.is_displayed():
                        return e
            except Exception:
                pass
            if self.recover_error_state():
                deadline = time.time() + timeout
                continue
            time.sleep(0.15)
        return None

    def _dump_debug_source(self, tag):
        try:
            path = ROOT / 'logs' / f'debug_{tag}.xml'
            path.write_text(self.driver.page_source, encoding='utf-8')
            log.error('Page state dumped to %s', path)
        except Exception:
            pass

    def verify_policy_and_fare(self):
        if self.exists(self.L.FARE_ICON, 5):
            before = self.labels_lower()
            self.click(self.L.FARE_ICON)
            self.await_labels_change(before, 2)
            entries = self.capture_text_entries()
            self.store_details(FARE_DETAILS, 'TRIP DETAILS FARE INFO', entries)
            self.click_in_app_close(wait=3)
            self.await_labels_change(set(before) | {t for _, _, t in entries}, 1.5)
        for txt in ('VIEW FLIGHT & FARE DETAILS', 'VIEW FLIGHT'):
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{txt}")')
            if self.exists(by, 2):
                before = self.labels_lower()
                self.click(by)
                self.await_labels_change(before, 2)
                self.click_in_app_close(wait=3)
                break
