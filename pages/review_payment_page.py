import html
import re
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
PAYMENT_MARKERS_LOWER = tuple(m.lower() for m in PAYMENT_MARKERS)
DISMISS_LABELS = ('NO THANKS', 'No Thanks', 'NOT NOW', 'Not Now', 'SKIP', 'Skip', 'GOT IT', 'Got it')
NODE_TEXT_RE = re.compile(r'<[A-Za-z][^>]*?text="([^"]+)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')


class ReviewPaymentPage(BasePage):
    TICKET_CHANGES_HINT = (AppiumBy.ANDROID_UIAUTOMATOR,
                           'new UiSelector().textContains("Changes in Ticket Inclusions")')
    CONTINUE_TO_PAY = (AppiumBy.ANDROID_UIAUTOMATOR,
                       'new UiSelector().textMatches("(?i)^continue to pay$")')

    def continue_until_proceed_to_pay(self, max_clicks=40):
        for _ in range(max_clicks):
            labels = self._screen_labels()
            if self._has_text(labels, 'proceed to payment', 'proceed to pay'):
                log.info('PROCEED TO PAYMENT visible')
                return True
            if self._has_text(labels, 'sold out'):
                return self._handle_sold_out()
            if self._has_text(labels, 'changes in ticket inclusions'):
                self._handle_ticket_inclusion_changes()
                continue
            if self._tap_first(labels, 'no, let me choose'):
                log.info('Seat dialog: No, Let Me Choose')
                time.sleep(0.4)
                continue
            if self._tap_first(labels, 'book without trip secure'):
                log.info('Trip Secure: Book without Trip Secure')
                time.sleep(0.4)
                continue
            if self._tap_first(labels, 'continue to pay'):
                log.info('Clicked Continue to Pay')
                time.sleep(0.4)
                continue
            if self._has_text(labels, 'no, select meal'):
                if self._tap_continue_flow(labels):
                    log.info('Meal dialog: Continue (skipping free meal)')
                    continue
            if self._tap_first(labels, 'confirm & continue', 'confirm and continue'):
                log.info('Clicked Confirm & continue')
                time.sleep(0.4)
                continue
            if self._tap_continue_flow(labels):
                continue
            if self._tap_first(labels, 'got it', 'ok', 'skip', 'no thanks', 'not now', 'maybe later'):
                log.info('Dismissed popup')
                time.sleep(0.4)
                continue
            if not labels and self.recover_error_state():
                continue
            time.sleep(0.4)
        return self._has_text(self._screen_labels(), 'proceed to payment', 'proceed to pay')

    def proceed_to_pay(self, max_steps=40):
        if not self.exists(self.L.PROCEED_TO_PAY, 5):
            log.warning('PROCEED TO PAYMENT not visible before clicking')
            return False
        self.click(self.L.PROCEED_TO_PAY)
        log.info('Clicked PROCEED TO PAYMENT')
        time.sleep(1.5)
        deadline = time.time() + 300
        while time.time() < deadline:
            labels = self._screen_labels()
            if self._is_payment_page(labels):
                log.info('PAYMENT PAGE reached')
                self.dump_payment_details()
                return True
            if self._has_text(labels, 'sold out'):
                return self._handle_sold_out()
            if self._has_text(labels, 'changes in ticket inclusions'):
                self._handle_ticket_inclusion_changes()
                continue
            if self._has_text(labels, 'please wait'):
                self._wait_please_wait(90)
                continue
            if self._tap_first(labels, 'no, let me choose'):
                log.info('Seat dialog: No, Let Me Choose')
                time.sleep(0.4)
                continue
            if self._tap_first(labels, 'book without trip secure'):
                log.info('Trip Secure: Book without Trip Secure')
                time.sleep(0.4)
                continue
            if self._tap_first(labels, 'continue to pay'):
                log.info('Clicked Continue to Pay')
                time.sleep(0.4)
                continue
            if self._has_text(labels, 'no, select meal'):
                if self._tap_continue_flow(labels):
                    log.info('Meal dialog: Continue (skipping free meal)')
                    continue
            if self._tap_first(labels, 'confirm & continue', 'confirm and continue'):
                log.info('Clicked Confirm & continue')
                time.sleep(0.4)
                continue
            if self._tap_continue_flow(labels):
                continue
            if self._tap_first(labels, 'got it', 'ok', 'skip', 'no thanks', 'not now', 'maybe later'):
                log.info('Dismissed popup')
                time.sleep(0.4)
                continue
            if not labels and self.recover_error_state():
                continue
            time.sleep(0.5)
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
            base = self.capture_text_entries()
            expanded = self._toggle_total_due()
            lines = [f'PAYMENT PAGE DETAILS - {time.strftime("%Y-%m-%d %H:%M:%S")}', '=' * 60]
            lines += [f'[{y:>5},{x:>4}] {t}' for y, x, t in base]
            if expanded:
                lines += ['', 'TOTAL DUE - EXPANDED FARE BREAKUP', '=' * 60]
                lines += [f'[{y:>5},{x:>4}] {t}' for y, x, t in expanded]
            PAYMENT_DETAILS.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            log.info('PAYMENT DETAILS stored: %s (%s elements, expanded=%s)',
                     PAYMENT_DETAILS, len(base), len(expanded))
            return base
        except Exception as e:
            log.warning('Payment details capture failed: %s', e)
            return []

    def _toggle_total_due(self):
        el = None
        try:
            for e in self.driver.find_elements(
                    AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Total Due")'):
                if e.is_displayed():
                    el = e
                    break
        except Exception:
            el = None
        if el is None:
            log.warning('Total Due text not found; skipping breakup expand')
            return None
        try:
            r = el.rect
            size = self.driver.get_window_size()
            pos = (size['width'] - 60, r['y'] + r['height'] // 2)
            best, best_dx = None, None
            try:
                candidates = self.driver.find_elements(
                    AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().clickable(true)')
            except Exception:
                candidates = []
            for c in candidates:
                try:
                    if not c.is_displayed():
                        continue
                    cr = c.rect
                    cy = cr['y'] + cr['height'] // 2
                    if abs(cy - (r['y'] + r['height'] // 2)) <= 70 and cr['x'] >= r['x'] + r['width'] - 20:
                        dx = cr['x'] - (r['x'] + r['width'])
                        if best_dx is None or dx < best_dx:
                            best, best_dx = c, dx
                except Exception:
                    continue
            if best is not None:
                br = best.rect
                pos = (br['x'] + br['width'] // 2, br['y'] + br['height'] // 2)
            self.driver.tap([pos], 100)
            time.sleep(1.2)
            expanded = self.capture_text_entries()
            self.driver.tap([pos], 100)
            time.sleep(1.0)
            log.info('Total Due breakup expanded/collapsed (%s elements)', len(expanded))
            return expanded
        except Exception as e:
            log.warning('Total Due expand/collapse failed: %s', e)
            return None

    def _screen_labels(self):
        labels = {}
        try:
            src = self.driver.page_source
        except Exception:
            return labels
        try:
            size = self.driver.get_window_size()
            w, h = size['width'], size['height']
        except Exception:
            w, h = 1080, 2400
        for m in NODE_TEXT_RE.finditer(src):
            label = html.unescape(m.group(1)).strip()
            if not label:
                continue
            x1, y1, x2, y2 = (int(m.group(i)) for i in range(2, 6))
            if x2 <= x1 or y2 <= y1:
                continue
            if y2 <= 0 or y1 >= h or x2 <= 0 or x1 >= w:
                continue
            labels.setdefault(label, ((x1 + x2) // 2, (y1 + y2) // 2))
        return labels

    def _has_text(self, labels, *terms):
        return any(term in label.lower() for label in labels for term in terms)

    def _tap_first(self, labels, *terms):
        for term in terms:
            for label, pos in labels.items():
                if term in label.lower():
                    self.driver.tap([pos], 80)
                    return True
        return False

    def _tap_continue_flow(self, labels):
        before = {k for k in labels if 'continue' not in k.lower()}
        target = None
        if self._has_text(labels, 'no, select meal'):
            titled = [pos for label, pos in labels.items() if label == 'Continue']
            if titled:
                target = titled[0]
        if not target:
            exact = [pos for label, pos in labels.items() if label == 'CONTINUE']
            if exact:
                target = max(exact, key=lambda p: p[1])
        if not target:
            for label, pos in labels.items():
                if 'continue' in label.lower() and 'confirm' not in label.lower():
                    target = pos
                    break
        if not target:
            return False
        self.driver.tap([target], 80)
        log.info('Clicked Continue')
        deadline = time.time() + 20
        while time.time() < deadline:
            now = self._screen_labels()
            if self._has_text(now, 'proceed to payment', 'proceed to pay'):
                return True
            if {k for k in now if 'continue' not in k.lower()} != before:
                return True
            time.sleep(0.5)
        return True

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

    def _handle_ticket_inclusion_changes(self):
        if not self.exists(self.TICKET_CHANGES_HINT, 1):
            return False
        log.info('"Look Out For Changes in Ticket Inclusions" dialog detected')
        deadline = time.time() + 10
        while time.time() < deadline:
            el = self._find_displayed(self.CONTINUE_TO_PAY)
            if el:
                self._tap_el(el)
                log.info('Clicked Continue to Pay (ticket inclusions dialog)')
                time.sleep(1.5)
                return True
            self._nudge_scroll()
        log.warning('Continue to Pay not found in inclusions dialog')
        return False

    def _find_displayed(self, by):
        try:
            for el in self.driver.find_elements(*by):
                if el.is_displayed():
                    return el
        except Exception:
            pass
        return None

    def _tap_el(self, el):
        try:
            el.click()
        except Exception:
            r = el.rect
            self.driver.tap([(r['x'] + r['width'] // 2, r['y'] + r['height'] // 2)], 80)

    def _handle_sold_out(self):
        if not self.exists(self.L.SOLD_OUT, 1):
            return False
        self.sold_out = True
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
        return self._is_payment_page(self._screen_labels())

    def _is_payment_page(self, labels):
        return any(m in label.lower() for label in labels for m in PAYMENT_MARKERS_LOWER)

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
