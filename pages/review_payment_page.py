import time
from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy

from pages.base_page import BasePage
from utils.logger import get_logger
from utils.waits import swipe

log = get_logger()

ROOT = Path(__file__).resolve().parents[1]
SOLD_LOG = ROOT / 'logs' / 'soldout.log'
SOLD_SHOTS = ROOT / 'screenshots' / 'passed'
PAYMENT_DETAILS = ROOT / 'reports' / 'payment_details.txt'
PAYMENT_SHOT = ROOT / 'reports' / 'payment_page.png'

PAYMENT_MARKERS = ('UPI', 'Credit/Debit Card', 'Credit Card', 'Debit Card', 'Net Banking',
                   'Wallets', 'Pay Now', 'Payment Options', 'Add New Card')
DISMISS_LABELS = ('NO THANKS', 'No Thanks', 'NOT NOW', 'Not Now', 'SKIP', 'Skip', 'GOT IT', 'Got it')


class ReviewPaymentPage(BasePage):
    def continue_until_proceed_to_pay(self, max_clicks=20):
        for _ in range(max_clicks):
            if self._handle_sold_out():
                return True
            if self.exists(self.L.PROCEED_TO_PAY, 2):
                return True
            if self._skip_optional_extras():
                continue
            if self.exists(self.L.CONTINUE, 2):
                self._click_bottom(self.L.CONTINUE)
                log.info('Clicked CONTINUE')
                time.sleep(1.5)
                continue
            if self.exists(self.L.NO_LET_ME_CHOOSE, 2):
                self.click(self.L.NO_LET_ME_CHOOSE)
                log.info('Seat dialog: No, Let Me Choose')
                time.sleep(1.5)
                continue
            if self.exists(self.L.PLEASE_WAIT, 1):
                self._wait_please_wait(90)
                continue
            if self.exists(self.L.CONTINUE_LABEL, 1):
                self.click(self.L.CONTINUE_LABEL)
                log.info('Clicked Continue')
                time.sleep(1.5)
                continue
            if not self.click_in_app_close(wait=1):
                time.sleep(1)
        return self.exists(self.L.PROCEED_TO_PAY, 5)

    def proceed_to_pay(self, max_steps=12):
        if not self.exists(self.L.PROCEED_TO_PAY, 5):
            log.warning('PROCEED TO PAYMENT not visible before clicking')
            return False
        self.click(self.L.PROCEED_TO_PAY)
        log.info('Clicked PROCEED TO PAYMENT')
        time.sleep(2)
        for _ in range(max_steps):
            if self._payment_page_visible():
                log.info('PAYMENT PAGE reached')
                self.dump_payment_details()
                return True
            if self._handle_sold_out():
                return True
            if self._skip_optional_extras(scroll_review=True):
                continue
            if self.exists(self.L.PLEASE_WAIT, 1):
                self._wait_please_wait(90)
                continue
            time.sleep(1)
        return self._payment_page_visible()

    def confirm_and_continue(self):
        if self.exists(self.L.CONFIRM_CONTINUE, 2):
            self.click(self.L.CONFIRM_CONTINUE)

    def dump_payment_details(self):
        try:
            PAYMENT_DETAILS.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.driver.save_screenshot(str(PAYMENT_SHOT))
            except Exception as e:
                log.warning('Payment page screenshot failed: %s', e)
            entries = []
            seen = set()
            for el in self.driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches(".+")'):
                try:
                    if not el.is_displayed():
                        continue
                    t = (el.text or '').strip()
                    if not t or len(t) > 200 or t in seen:
                        continue
                    seen.add(t)
                    r = el.rect
                    entries.append((r['y'], r['x'], t))
                except Exception:
                    continue
            entries.sort(key=lambda x: (x[0], x[1]))
            lines = [f'PAYMENT PAGE DETAILS - {time.strftime("%Y-%m-%d %H:%M:%S")}', '=' * 60]
            lines += [f'[{y:>5},{x:>4}] {t}' for y, x, t in entries]
            PAYMENT_DETAILS.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            log.info('PAYMENT DETAILS stored: %s (%s elements)', PAYMENT_DETAILS, len(entries))
            return entries
        except Exception as e:
            log.warning('Payment details capture failed: %s', e)
            return []

    def _skip_optional_extras(self, scroll_review=False):
        if self.exists(self.L.TRIP_SECURE_DECLINE, 1):
            self.click(self.L.TRIP_SECURE_DECLINE)
            log.info('Trip Secure: Book without Trip Secure')
            time.sleep(1.5)
            return True
        if self.exists(self.L.MEAL_DIALOG_HINT, 1):
            if self.exists(self.L.CONTINUE_LABEL, 1):
                self.click(self.L.CONTINUE_LABEL)
                log.info('Meal dialog: Continue (skipping free meal)')
                time.sleep(1.5)
                return True
        if self.exists(self.L.NO_LET_ME_CHOOSE, 1):
            self.click(self.L.NO_LET_ME_CHOOSE)
            log.info('Seat dialog: No, Let Me Choose')
            time.sleep(1.5)
            return True
        if self.exists(self.L.CONFIRM_CONTINUE, 1):
            if scroll_review:
                self._nudge_scroll()
            self.click(self.L.CONFIRM_CONTINUE)
            log.info('Clicked Confirm & continue')
            time.sleep(2)
            return True
        for label in DISMISS_LABELS:
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{label}")')
            if self.exists(by, 1):
                self.click(by)
                log.info('Dismissed popup via "%s"', label)
                time.sleep(1)
                return True
        return False

    def _handle_sold_out(self):
        if not self.exists(self.L.SOLD_OUT, 1):
            return False
        texts = sorted(t for t in self._visible_texts() if len(t) <= 80)
        message = ' | '.join(texts) if texts else 'Sold out!'
        SOLD_SHOTS.mkdir(parents=True, exist_ok=True)
        shot = SOLD_SHOTS / f"PASS_soldout_{time.strftime('%Y%m%d_%H%M%S')}.png"
        try:
            self.driver.save_screenshot(str(shot))
        except Exception:
            shot = 'n/a'
        SOLD_LOG.parent.mkdir(parents=True, exist_ok=True)
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | sold_out | {message} | screenshot={shot}\n"
        try:
            with open(SOLD_LOG, 'a', encoding='utf-8') as f:
                f.write(line)
        except Exception:
            pass
        log.warning('SOLD OUT (expected business outcome, treated as PASS): %s (stored in %s)', message, SOLD_LOG)
        if self.exists(self.L.OKAY, 2):
            self.click(self.L.OKAY)
            log.info('Sold out dialog dismissed with Okay; flow complete')
            time.sleep(2)
        return True

    def _wait_please_wait(self, timeout=90):
        log.info('Waiting for airline fare recheck...')
        deadline = time.time() + timeout
        while time.time() < deadline:
            if not self.exists(self.L.PLEASE_WAIT, 1):
                return True
            time.sleep(1)
        log.warning('Fare recheck modal still visible after %ss', timeout)
        return False

    def _payment_page_visible(self):
        texts = self._visible_texts()
        return any(m in texts for m in PAYMENT_MARKERS)

    def _visible_texts(self):
        texts = set()
        try:
            elements = self.driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches(".+")')
        except Exception:
            return texts
        for el in elements:
            try:
                if el.is_displayed():
                    t = (el.text or '').strip()
                    if t:
                        texts.add(t)
            except Exception:
                continue
        return texts

    def _click_bottom(self, by):
        try:
            elements = self.driver.find_elements(*by)
        except Exception:
            return False
        target, target_y = None, -1
        for el in elements:
            try:
                if not el.is_displayed():
                    continue
                r = el.rect
                cy = r['y'] + r['height'] // 2
                if cy > target_y:
                    target, target_y = el, cy
            except Exception:
                continue
        if target is None:
            return False
        try:
            target.click()
            return True
        except Exception:
            try:
                r = target.rect
                self.driver.tap([(r['x'] + r['width'] // 2, r['y'] + r['height'] // 2)], 80)
                return True
            except Exception:
                return False

    def _nudge_scroll(self):
        try:
            size = self.driver.get_window_size()
            swipe(self.driver, size['width'] // 2, int(size['height'] * 0.68),
                  size['width'] // 2, int(size['height'] * 0.50), duration_ms=300)
            time.sleep(0.4)
        except Exception:
            pass
