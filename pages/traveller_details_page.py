import calendar
import re
import time
from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy
from pages.base_page import BasePage
from utils.logger import get_logger
from utils.waits import swipe

log = get_logger()

ROOT = Path(__file__).resolve().parents[1]
TOAST_LOG = ROOT / 'logs' / 'toasts.log'
TOAST_SHOTS = ROOT / 'reports' / 'toasts'
FARE_DETAILS = ROOT / 'reports' / 'fare_details.txt'

ET = (AppiumBy.ID, 'com.makemytrip:id/et_passport_number')
DOB_INPUT = (AppiumBy.ID, 'com.makemytrip:id/et_date_of_birth')
CONFIRM = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("CONFIRM")')
CONTACT_CONFIRM = (AppiumBy.ID, 'com.makemytrip:id/contact_details_confirm_cta')
ADD_SECTION = (AppiumBy.ID, 'com.makemytrip:id/paxDetailsScrollableContents')
PAX_TITLE = (AppiumBy.ID, 'com.makemytrip:id/paxTitle')
PAX_COUNT = (AppiumBy.ID, 'com.makemytrip:id/paxNeedToAdd')
PAX_NAME = (AppiumBy.ID, 'com.makemytrip:id/gst_title')
NUMBER_PICKERS = (AppiumBy.ID, 'android:id/numberpicker_input')
EMAIL_CTA = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Add Email ID")')
ADD_TEXT = {'adult': '+ ADD NEW ADULT', 'child': '+ ADD NEW CHILD', 'infant': '+ ADD NEW INFANT'}
TOASTS = (
    (AppiumBy.XPATH, '//android.widget.Toast'),
    (AppiumBy.XPATH, '//*[contains(@class, "Toast")]'),
    (AppiumBy.CLASS_NAME, 'android.widget.Toast'),
)
PROCEED = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("(?i).*proceed.*pay.*")')

OK_LABELS = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches("(?i)^(ok|set|done|save)$")')


class TravellerDetailsPage(BasePage):

    def __init__(self, driver):
        super().__init__(driver)
        self._ticked = set()

    def wait_loaded(self, timeout=45):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._find_displayed(PAX_TITLE) or self._find_displayed(EMAIL_CTA):
                return True
            if self.recover_error_state():
                deadline = time.time() + timeout
                continue
            time.sleep(1)
        raise AssertionError('Traveller details page did not load')

    def add_adult(self, first, last, gender, total=2):
        self._add_person('adult', first, last, gender, total=total)

    def add_child(self, first, last, gender, total=3):
        self._add_person('child', first, last, gender, total=total)

    def add_infant(self, first, last, dob, gender='FEMALE', total=1):
        self._add_person('infant', first, last, gender, dob=dob, total=total)

    def confirm_existing_section(self, kind, total, dob=None):
        self._scroll_to_header(kind)
        if kind == 'infant' and dob is not None:
            rows = self._section_rows('infant')
            if rows:
                first, _, last = rows[0].partition(' ')
                self._confirm_existing('infant', first, last, dob=dob)
        processed = set()
        for _ in range(total * 2 + 4):
            self._scroll_to_header(kind)
            count = self._section_count(total)
            if count is not None and count >= total:
                log.info('%s SECTION COMPLETE: %d/%d added', kind.upper(), count, total)
                return True
            rows = [r for r in self._section_rows(kind) if r not in processed]
            if not rows:
                self._scroll_down()
                rows = [r for r in self._section_rows(kind) if r not in processed]
                if not rows:
                    break
            name = rows[0]
            processed.add(name)
            first, _, last = name.partition(' ')
            self._confirm_existing(kind, first, last, dob=dob if kind == 'infant' else None)
        count = self._section_count(total)
        if count is not None and count >= total:
            log.info('%s SECTION COMPLETE: %d/%d added', kind.upper(), count, total)
            return True
        log.warning('%s section not full: %s/%s added', kind, count, total)
        return False

    def verify_section(self, kind, total, first=None):
        count = None
        for _ in range(3):
            self._scroll_to_header(kind)
            count = self._section_count(total)
            if count is not None and count >= total:
                log.info('%s SECTION COMPLETE: %d/%d added', kind.upper(), count, total)
                return
            if first:
                self._scroll_to_name(first)
                count = self._section_count(total)
                if count is not None and count >= total:
                    log.info('%s SECTION COMPLETE: %d/%d added', kind.upper(), count, total)
                    return
            self._nudge_main()
        raise AssertionError(f'{kind} section incomplete: {count}/{total} added')

    def try_add_extra_infant(self, first, last):
        toast = None
        before = self._visible_texts()
        try:
            if self._form_open():
                self._close_form()
            el = self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{ADD_TEXT["infant"]}")'))
            if not el:
                scrolled = (
                    AppiumBy.ANDROID_UIAUTOMATOR,
                    'new UiScrollable(new UiSelector().resourceId("com.makemytrip:id/paxDetailsScrollableContents"))'
                    f'.scrollIntoView(new UiSelector().text("{ADD_TEXT["infant"]}"))',
                )
                try:
                    el = self.driver.find_element(*scrolled)
                except Exception:
                    el = None
            if el:
                self._tap(el)
                self._save_toast_screenshot('extra_infant_attempt')
                toast = self._capture_toast(2) or self._capture_new_warning(before, 6)
            else:
                log.warning('Extra infant CTA not found; skipping attempt')
        except Exception as e:
            log.warning('Extra infant attempt failed (ignored): %s', e)
        try:
            if self._form_open():
                self._close_form()
        except Exception:
            pass
        if toast:
            self._store_toast(first, last, toast)
        else:
            log.warning('No toast shown for extra infant %s %s (ignored)', first, last)
        return toast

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

    def _capture_new_warning(self, before, timeout=6):
        keywords = ('infant', 'maximum', 'limit', 'allowed', 'cannot', 'can not', "can't", 'only')
        deadline = time.time() + timeout
        while time.time() < deadline:
            new = self._visible_texts() - before
            for text in new:
                low = text.lower()
                if len(text) <= 120 and any(k in low for k in keywords):
                    self._save_toast_screenshot('extra_infant_warning')
                    return text
            time.sleep(0.2)
        return None

    def _capture_toast(self, timeout=8):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for by in TOASTS:
                try:
                    elements = self.driver.find_elements(*by)
                except Exception:
                    continue
                for el in elements:
                    text = self._text(el)
                    if text:
                        self._save_toast_screenshot()
                        return text
            time.sleep(0.25)
        try:
            src = self.driver.page_source or ''
        except Exception:
            return None
        for m in re.finditer(r'<node\b[^>]*>', src):
            tag = m.group(0)
            if 'Toast' in tag:
                t = re.search(r'\btext="([^"]+)"', tag)
                if t:
                    self._save_toast_screenshot()
                    return t.group(1)
        return None

    def _store_toast(self, first, last, toast):
        TOAST_LOG.parent.mkdir(parents=True, exist_ok=True)
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | extra_infant | {first} {last} | {toast}\n"
        try:
            with open(TOAST_LOG, 'a', encoding='utf-8') as f:
                f.write(line)
        except Exception:
            pass
        log.info('TOAST CAPTURED (extra infant %s %s): %s', first, last, toast)

    def _save_toast_screenshot(self, prefix='extra_infant_toast'):
        TOAST_SHOTS.mkdir(parents=True, exist_ok=True)
        path = TOAST_SHOTS / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}.png"
        try:
            self.driver.save_screenshot(str(path))
        except Exception:
            pass

    def _close_form(self):
        for by in (
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description("CLOSE")'),
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionMatches("(?i)^(close|close sheet|dismiss)$")'),
            (AppiumBy.ID, 'com.makemytrip:id/back_button'),
        ):
            el = self._find_displayed(by)
            if el:
                self._tap(el)
                if self._wait_form(False, 3):
                    return True
        return not self._form_open()

    def _add_person(self, kind, first, last, gender, dob=None, total=None):
        if self._form_open():
            self._close_form()
        if f'{first} {last}' in self._ticked:
            return
        if self._person_present(first, last):
            if self._confirm_existing(kind, first, last, dob=dob):
                return
            log.warning('Could not confirm existing %s %s; adding instead', kind, first, last)
        for attempt in range(1, 4):
            if not self._form_open():
                self._open_form(kind)
            self._pick_gender(gender)
            self._fill_name(first, last)
            if dob is not None and not self._fill_dob(dob):
                log.warning('DOB entry failed for %s %s (attempt %d)', first, last, attempt)
                continue
            self._confirm()
            if self._wait_person_added(first, last, 15):
                return
        raise AssertionError(f'Could not add {kind} {first} {last}')

    def _confirm_existing(self, kind, first, last, dob=None):
        name = f'{first} {last}'
        for attempt in range(1, 4):
            if self._form_open():
                self._close_form()
            if not self._tap_pencil(name):
                log.warning('Pencil not found for existing %s %s (attempt %d)', kind, name, attempt)
                self._nudge_main()
                continue
            if not self._wait_form(True, 6):
                log.warning('Form did not open for existing %s %s (attempt %d)', kind, name, attempt)
                continue
            if kind == 'infant' and dob is not None:
                if not self._fill_dob(dob):
                    log.warning('DOB update failed for existing infant %s', name)
                    self._close_form()
                    continue
            self._confirm()
            if self._wait_form(False, 8):
                self._ticked.add(name)
                log.info('EXISTING %s CONFIRMED: %s', kind.upper(), name)
                return True
            log.warning('Form did not close for existing %s %s (attempt %d)', kind, name, attempt)
        return False

    def _tap_pencil(self, name):
        for _ in range(3):
            if self._myra_open():
                self._close_myra()
            el = self._name_row(name)
            if el is None:
                if not self._scroll_to_name(name):
                    return False
                el = self._name_row(name)
            if el is None:
                return False
            r = el.rect
            size = self.driver.get_window_size()
            cy = r['y'] + r['height'] // 2
            if cy > size['height'] * 0.62:
                self._scroll_down(0.35)
                continue
            if cy < size['height'] * 0.18:
                self._scroll_up(0.35)
                continue
            try:
                self.driver.tap([(size['width'] - 100, cy)], 80)
            except Exception:
                return False
            time.sleep(0.5)
            if self._myra_open():
                self._close_myra()
                continue
            if self._form_open():
                return True
            self._scroll_down(0.2)
        return self._form_open()

    def _myra_open(self):
        return self._find_displayed(
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description("Close Myra")')) is not None

    def _close_myra(self):
        el = self._find_displayed(
            (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description("Close Myra")'))
        if el:
            self._tap(el)
            time.sleep(0.6)
            return True
        return False

    def _name_row(self, name):
        try:
            elements = self.driver.find_elements(*PAX_NAME)
        except Exception:
            return None
        for el in elements:
            try:
                if el.is_displayed() and (el.text or '').strip() == name:
                    return el
            except Exception:
                continue
        return None

    def _scroll_to_name(self, name):
        if self._name_row(name) is not None:
            return True
        sel = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            'new UiScrollable(new UiSelector().resourceId("com.makemytrip:id/paxDetailsScrollableContents"))'
            f'.scrollIntoView(new UiSelector().text("{name}"))',
        )
        try:
            self.driver.find_element(*sel)
            time.sleep(0.3)
            if self._name_row(name) is not None:
                return True
        except Exception:
            pass
        if self._scroll_to_top():
            try:
                self.driver.find_element(*sel)
                time.sleep(0.3)
                return self._name_row(name) is not None
            except Exception:
                return False
        return False

    def _scroll_up(self, percent=0.8):
        s = self.driver.get_window_size()
        try:
            self.driver.execute_script('mobile: scrollGesture', {
                'left': 0, 'top': int(s['height'] * 0.16),
                'width': s['width'], 'height': int(s['height'] * 0.62),
                'direction': 'up', 'percent': percent})
            time.sleep(0.4)
            return True
        except Exception:
            return False

    def _scroll_to_top(self):
        for _ in range(5):
            if 'adult' in self._header_bounds():
                return True
            if not self._scroll_up():
                break
        return 'adult' in self._header_bounds()

    def _scroll_to_header(self, kind):
        pattern = {'adult': 'ADULT', 'child': 'CHILD', 'infant': 'INFANT'}[kind]
        if self._header_bounds().get(kind):
            return True
        sel = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            'new UiScrollable(new UiSelector().resourceId("com.makemytrip:id/paxDetailsScrollableContents"))'
            f'.scrollIntoView(new UiSelector().textMatches("(?i)^{pattern}.*"))',
        )
        try:
            self.driver.find_element(*sel)
            time.sleep(0.3)
            if self._header_bounds().get(kind):
                return True
        except Exception:
            pass
        for _ in range(5):
            if not self._scroll_up():
                break
            if self._header_bounds().get(kind):
                return True
        return self._header_bounds().get(kind) is not None

    def _header_bounds(self):
        bounds = {}
        for kind, pattern in (('adult', 'ADULT'), ('child', 'CHILD'), ('infant', 'INFANT')):
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textMatches("(?i)^{pattern}.*")')
            try:
                elements = self.driver.find_elements(*by)
            except Exception:
                continue
            for el in elements:
                try:
                    if el.is_displayed():
                        r = el.rect
                        bounds[kind] = (r['y'], r['y'] + r['height'])
                        break
                except Exception:
                    continue
        return bounds

    def _section_rows(self, kind):
        bounds = self._header_bounds()
        if kind not in bounds:
            return []
        y0 = bounds[kind][1]
        later = [b[0] for k, b in bounds.items() if k != kind and b[0] > y0]
        y1 = min(later) if later else None
        rows = []
        try:
            elements = self.driver.find_elements(*PAX_NAME)
        except Exception:
            return []
        for el in elements:
            try:
                if not el.is_displayed():
                    continue
                text = (el.text or '').strip()
                if not self._looks_like_name(text):
                    continue
                r = el.rect
                cy = r['y'] + r['height'] // 2
                if cy > y0 and (y1 is None or cy < y1):
                    rows.append((cy, text))
            except Exception:
                continue
        rows.sort()
        return [text for _, text in rows]

    @staticmethod
    def _looks_like_name(text):
        words = text.split()
        return 1 <= len(words) <= 3 and all(w.replace("'", '').replace('-', '').isalpha() for w in words)

    def _scroll_down(self, percent=0.8):
        s = self.driver.get_window_size()
        try:
            self.driver.execute_script('mobile: scrollGesture', {
                'left': 0, 'top': int(s['height'] * 0.16),
                'width': s['width'], 'height': int(s['height'] * 0.62),
                'direction': 'down', 'percent': percent})
            time.sleep(0.4)
            return True
        except Exception:
            return False

    def _section_count(self, total):
        try:
            elements = self.driver.find_elements(*PAX_COUNT)
        except Exception:
            return None
        for el in elements:
            try:
                if not el.is_displayed():
                    continue
                m = re.match(r'(\d+)\s*/\s*(\d+)', (el.text or '').strip())
                if m and int(m.group(2)) == total:
                    return int(m.group(1))
            except Exception:
                continue
        return None

    def _person_present(self, first, last):
        full = f'{first} {last}'
        if self._form_open():
            return False
        candidates = (
            f'new UiSelector().textContains("{full}")',
            f'new UiSelector().textContains("{first}").textContains("{last}")',
        )
        for sel in candidates:
            if self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR, sel)):
                return True
        if self._scroll_to_name(full) and self._name_row(full) is not None:
            return True
        try:
            src = self.driver.page_source or ''
        except Exception:
            return False
        return full in src or (first in src and last in src)

    def _wait_person_added(self, first, last, timeout=15):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if not self._form_open() and self._person_present(first, last):
                return True
            time.sleep(0.4)
        return not self._form_open() and self._person_present(first, last)

    def _open_form(self, kind):
        self.wait_loaded(30)
        by_text = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{ADD_TEXT[kind]}")')
        scrolled = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            'new UiScrollable(new UiSelector().resourceId("com.makemytrip:id/paxDetailsScrollableContents"))'
            f'.scrollIntoView(new UiSelector().text("{ADD_TEXT[kind]}"))',
        )
        for attempt in range(4):
            if self._form_open():
                return
            el = None
            try:
                el = self.driver.find_element(*scrolled)
            except Exception:
                el = self._find_displayed(by_text)
            if el:
                self._tap(el)
                if self._wait_form(True, 4):
                    return
            if attempt == 1:
                self._scroll_to_top()
            self._nudge_main()
        raise AssertionError(f'Add traveller form did not open for {kind}')

    def _form_open(self):
        return self._find_displayed(ET) is not None

    def _wait_form(self, open_state, timeout=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._form_open() == open_state:
                return True
            time.sleep(0.3)
        return self._form_open() == open_state

    def _edit_fields(self):
        try:
            return [e for e in self.driver.find_elements(*ET) if e.is_displayed()]
        except Exception:
            return []

    def _pick_gender(self, gender):
        text = 'FEMALE' if str(gender).upper().startswith('F') else 'MALE'
        by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{text}")')
        el = self._find_displayed(by)
        if el:
            self._tap(el)
            time.sleep(0.2)

    def _fill_name(self, first, last):
        fields = self._edit_fields()
        if len(fields) < 2:
            return False
        ok_first = self._type_field(fields[0], first)
        ok_last = self._type_field(fields[1], last)
        self._hide_keyboard_safe()
        return ok_first and ok_last

    def _type_field(self, el, value):
        value = str(value)
        if self._text(el) == value:
            return True
        for _ in range(2):
            try:
                self._tap(el)
                time.sleep(0.2)
                try:
                    el.clear()
                except Exception:
                    pass
                el.send_keys(value)
                time.sleep(0.3)
                if self._text(el) == value:
                    return True
            except Exception:
                time.sleep(0.3)
        return False

    def _fill_dob(self, dob):
        el = self._find_displayed(DOB_INPUT)
        if not el:
            self._nudge_modal()
            el = self._find_displayed(DOB_INPUT)
        if not el:
            log.warning('DOB field not found')
            return False
        self._tap(el)
        if not self._wait_pickers(6):
            log.warning('DOB picker did not open')
            return False
        expected = (str(dob.day), calendar.month_abbr[dob.month], str(dob.year))
        for attempt in range(1, 4):
            for index in range(3):
                self._set_picker_field(index, expected[index])
            actual = [self._text(p) for p in self._number_pickers()]
            if self._pickers_match(actual, expected):
                break
            log.warning('DOB picker values %s != %s (attempt %d)', actual, list(expected), attempt)
            time.sleep(0.3)
        else:
            log.warning('Could not set DOB picker values to %s', expected)
            self._close_picker()
            return False
        done = self._find_displayed(OK_LABELS)
        if not done:
            self._hide_keyboard_safe()
            done = self._find_displayed(OK_LABELS)
        if not done:
            log.warning('DOB picker DONE/OK button not found')
            self._close_picker()
            return False
        self._tap(done)
        deadline = time.time() + 5
        while time.time() < deadline and self._number_pickers():
            time.sleep(0.3)
        if self._number_pickers():
            log.warning('DOB picker did not close')
            self._close_picker()
            return False
        el = self._find_displayed(DOB_INPUT)
        if not self._dob_matches(el, dob):
            log.warning('DOB field mismatch: expected %s, got %r', dob.isoformat(), self._text(el) if el else None)
            return False
        log.info('DOB SET: %s', dob.isoformat())
        return True

    def _set_picker_field(self, index, expected):
        for attempt in range(1, 4):
            pickers = self._number_pickers()
            if index >= len(pickers):
                return False
            if self._picker_matches(self._text(pickers[index]), expected):
                return True
            try:
                picker = pickers[index]
                self._tap(picker)
                time.sleep(0.2)
                try:
                    picker.clear()
                except Exception:
                    pass
                time.sleep(0.15)
                if expected.isdigit():
                    self._type_digits(expected)
                else:
                    self._type_letters(expected)
                time.sleep(0.3)
            except Exception as e:
                log.warning('DOB picker field %d type failed: %s', index, e)
            pickers = self._number_pickers()
            if index < len(pickers) and self._picker_matches(self._text(pickers[index]), expected):
                return True
            current = self._text(pickers[index]) if index < len(pickers) else None
            log.warning('DOB picker field %d value %r != %r (attempt %d)', index, current, expected, attempt)
            time.sleep(0.2)
        return False

    def _picker_matches(self, text, expected):
        text = (text or '').strip()
        if expected.isdigit():
            try:
                return int(text) == int(expected)
            except ValueError:
                return False
        return text.lower() == expected.lower()

    def _pickers_match(self, actual, expected):
        return len(actual) >= 3 and all(self._picker_matches(actual[i], expected[i]) for i in range(3))

    def _type_digits(self, value):
        for ch in str(value):
            self.driver.press_keycode(7 + int(ch))
            time.sleep(0.15)

    def _type_letters(self, value):
        for i, ch in enumerate(value):
            keycode = 29 + (ord(ch.lower()) - ord('a'))
            self.driver.press_keycode(keycode, metastate=1 if i == 0 else None)
            time.sleep(0.1)

    def _wait_pickers(self, timeout):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._number_pickers():
                return True
            time.sleep(0.3)
        return False

    def _dob_matches(self, el, dob):
        text = self._text(el)
        m = re.search(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})', text)
        if m:
            return (int(m.group(1)), int(m.group(2)), int(m.group(3))) == (dob.day, dob.month, dob.year)
        return text == f'{dob.day:02d}/{dob.month:02d}/{dob.year}'

    def _close_picker(self):
        for label in ('CANCEL', 'Cancel'):
            el = self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{label}")'))
            if el:
                self._tap(el)
                time.sleep(0.5)
                return True
        return False

    def _number_pickers(self):
        try:
            return [e for e in self.driver.find_elements(*NUMBER_PICKERS) if e.is_displayed()]
        except Exception:
            return []

    def _confirm(self):
        for _ in range(4):
            self._hide_keyboard_safe()
            el = self._find_displayed(CONFIRM)
            if el:
                self._tap(el)
                if self._wait_form(False, 5):
                    return True
            else:
                self._nudge_modal()
            time.sleep(0.3)
        return False

    def add_contact(self, email):
        if not self._form_open() and self._email_visible(email):
            log.info('CONTACT EMAIL ALREADY PRESENT: %s', email)
            return
        for _ in range(4):
            if self._form_open():
                if self._find_displayed(CONTACT_CONFIRM):
                    fields = self._edit_fields()
                    if fields and self._text(fields[0]) == email:
                        self._tap(self._find_displayed(CONTACT_CONFIRM))
                else:
                    self._close_form()
            if not self._form_open() and self._email_visible(email):
                log.info('CONTACT EMAIL ADDED: %s', email)
                return
            el = self._find_displayed(EMAIL_CTA)
            if not el:
                self._nudge_main()
                continue
            self._tap(el)
            if not self._wait_form(True, 6):
                continue
            fields = self._edit_fields()
            if not fields:
                continue
            field = fields[0]
            try:
                field.send_keys(email)
            except Exception:
                self._close_form()
                continue
            if self._text(field) != email:
                continue
            confirm = self._find_displayed(CONTACT_CONFIRM) or self._find_displayed(CONFIRM)
            if not confirm:
                continue
            self._tap(confirm)
            deadline = time.time() + 8
            while time.time() < deadline:
                if not self._form_open() and self._email_visible(email):
                    log.info('CONTACT EMAIL ADDED: %s', email)
                    return
                time.sleep(0.4)
        raise AssertionError(f'Could not add contact email {email}')

    def _email_visible(self, email):
        try:
            elements = self.driver.find_elements(
                AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{email}")')
        except Exception:
            return False
        for el in elements:
            try:
                if el.is_displayed() and email in (el.text or ''):
                    return True
            except Exception:
                continue
        return False

    def continue_next(self):
        self._hide_keyboard_safe()
        self._capture_footer_fare()
        for _ in range(3):
            el = self._bottom_element(self.L.CONTINUE)
            if not el:
                self._nudge_main()
                continue
            self._tap(el)
            deadline = time.time() + 8
            while time.time() < deadline:
                if not self._find_displayed(PAX_TITLE):
                    time.sleep(0.5)
                    return
                if self._find_displayed(PROCEED):
                    return
                time.sleep(0.3)
        raise AssertionError('CONTINUE did not advance from traveller details')

    def _capture_footer_fare(self):
        icon = self._find_displayed((AppiumBy.ID, 'com.makemytrip:id/review_fare_footer_image'))
        if not icon:
            log.warning('Footer fare info icon not found; skipping fare capture')
            return False
        before = {t for _, _, t in self.capture_text_entries()}
        self._tap(icon)
        time.sleep(1.5)
        entries = self.capture_text_entries()
        opened = {t for _, _, t in entries}
        if opened == before:
            log.warning('Footer fare info dialog did not open')
            return False
        self.store_details(FARE_DETAILS, 'TRAVELLER DETAILS FARE INFO', entries)
        for _ in range(3):
            if self.click_in_app_close(wait=2):
                time.sleep(0.6)
                if {t for _, _, t in self.capture_text_entries()} != opened:
                    log.info('Footer fare info stored and closed')
                    return True
        return False

    def _bottom_element(self, by):
        try:
            elements = self.driver.find_elements(*by)
        except Exception:
            return None
        best, best_y = None, -1
        for el in elements:
            try:
                if not el.is_displayed():
                    continue
                r = el.rect
                cy = r['y'] + r['height'] // 2
                if cy > best_y:
                    best, best_y = el, cy
            except Exception:
                continue
        return best

    def _find_displayed(self, by):
        try:
            elements = self.driver.find_elements(*by)
        except Exception:
            return None
        for el in elements:
            try:
                if el.is_displayed():
                    return el
            except Exception:
                continue
        return None

    def _text(self, el):
        try:
            return (el.text or '').strip()
        except Exception:
            return ''

    def _tap(self, el):
        try:
            el.click()
            return True
        except Exception:
            try:
                r = el.rect
                self.driver.tap([(r['x'] + r['width'] // 2, r['y'] + r['height'] // 2)], 80)
                return True
            except Exception:
                return False

    def _hide_keyboard_safe(self):
        try:
            if self.driver.is_keyboard_shown():
                self.driver.hide_keyboard()
                time.sleep(0.2)
        except Exception:
            pass

    def _nudge_main(self):
        s = self.driver.get_window_size()
        swipe(self.driver, s['width'] // 2, int(s['height'] * 0.72),
              s['width'] // 2, int(s['height'] * 0.48), duration_ms=250)
        time.sleep(0.2)

    def _nudge_modal(self):
        s = self.driver.get_window_size()
        swipe(self.driver, s['width'] // 2, int(s['height'] * 0.60),
              s['width'] // 2, int(s['height'] * 0.42), duration_ms=250)
        time.sleep(0.2)
