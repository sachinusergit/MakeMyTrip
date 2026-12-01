import calendar
import re
import time
from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy
from pages.base_page import BasePage
from utils.logger import get_logger
from utils.waits import screen_labels, screen_text_boxes, swipe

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
            low = self._labels_lower()
            if ('traveller details' in low or 'add email id' in low
                    or 'kindly add all travellers before proceeding' in low
                    or any(k.startswith('adult') for k in low)):
                return True
            if self.recover_error_state():
                deadline = time.time() + timeout
                continue
            time.sleep(0.15)
        raise AssertionError('Traveller details page did not load')

    def _labels(self):
        return screen_labels(self.driver)

    def _labels_lower(self):
        return {k.strip().lower() for k in self._labels()}

    def _label_pos(self, text_lower):
        for label, pos in self._labels().items():
            if label.strip().lower() == text_lower:
                return pos
        return None

    def _tap_label(self, text_lower):
        pos = self._label_pos(text_lower)
        if not pos:
            return False
        try:
            self.driver.tap([pos], 60)
            return True
        except Exception:
            return False

    def add_adult(self, first, last, gender, total=2):
        self._add_person('adult', first, last, gender, total=total)

    def add_child(self, first, last, gender, total=3):
        self._add_person('child', first, last, gender, total=total)

    def add_infant(self, first, last, dob, gender='FEMALE', total=1):
        self._add_person('infant', first, last, gender, dob=dob, total=total)

    def confirm_existing_section(self, kind, total, dob=None, people=None):
        gender_by_name = {}
        for p in people or []:
            gender_by_name[f"{p.get('first','')} {p.get('last','')}".strip().lower()] = p.get('gender')
        self._scroll_to_header(kind)
        if kind == 'infant' and dob is not None:
            rows = self._section_rows('infant')
            if rows:
                first, _, last = rows[0].partition(' ')
                g = gender_by_name.get(f'{first} {last}'.strip().lower())
                self._confirm_existing('infant', first, last, dob=dob, gender=g)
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
            g = gender_by_name.get(name.strip().lower())
            self._confirm_existing(kind, first, last, dob=dob if kind == 'infant' else None, gender=g)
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
                toast = self._capture_toast(1.5) or self._capture_new_warning(before, 1.5)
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
        return set(self._labels())

    def _capture_new_warning(self, before, timeout=3):
        keywords = ('infant', 'maximum', 'limit', 'allowed', 'cannot', 'can not', "can't", 'only')
        deadline = time.time() + timeout
        while time.time() < deadline:
            new = self._visible_texts() - before
            for text in new:
                low = text.lower()
                if len(text) <= 120 and any(k in low for k in keywords):
                    self._save_toast_screenshot('extra_infant_warning')
                    return text
            time.sleep(0.15)
        return None

    def _capture_toast(self, timeout=4):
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
            time.sleep(0.15)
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
        for _ in range(2):
            if not self._form_open():
                return True
            for cand in ('close', 'close sheet', 'dismiss'):
                if self._tap_label(cand):
                    if self._wait_form(False, 2):
                        return True
                    break
            el = self._find_displayed((AppiumBy.ID, 'com.makemytrip:id/back_button'))
            if el:
                self._tap(el)
                if self._wait_form(False, 2):
                    return True
            self._nudge_modal()
        return not self._form_open()

    def _add_person(self, kind, first, last, gender, dob=None, total=None):
        if self._form_open():
            self._close_form()
        if f'{first} {last}' in self._ticked:
            return
        if self._person_present(first, last):
            if self._confirm_existing(kind, first, last, dob=dob, gender=gender):
                return
            log.warning('Could not confirm existing %s %s; adding instead', kind, first, last)
        for attempt in range(1, 4):
            if self._form_open():
                self._close_form()
            if not self._form_open():
                self._open_form(kind)
            self._pick_gender(gender)
            if not self._fill_name(first, last):
                log.warning('Name entry failed for %s %s (attempt %d); retrying on same page', first, last, attempt)
                self._close_form()
                self._nudge_main()
                continue
            if dob is not None and not self._fill_dob(dob):
                log.warning('DOB entry failed for %s %s (attempt %d); retrying on same page', first, last, attempt)
                self._close_form()
                self._nudge_main()
                continue
            self._confirm()
            if self._wait_person_added(first, last, 10):
                return
            self._close_form()
            self._nudge_main()
        raise AssertionError(f'Could not add {kind} {first} {last}')

    def _confirm_existing(self, kind, first, last, dob=None, gender=None):
        name = f'{first} {last}'
        expected_gender = self._expected_gender(name, gender)
        for attempt in range(1, 4):
            if self._form_open():
                self._close_form()
            if not self._tap_pencil(name):
                log.warning('Pencil not found for existing %s %s (attempt %d)', kind, name, attempt)
                self._nudge_main()
                continue
            if not self._wait_form(True, 3):
                log.warning('Form did not open for existing %s %s (attempt %d)', kind, name, attempt)
                self._nudge_main()
                continue
            if expected_gender:
                if not self._pick_gender(expected_gender):
                    log.warning('GENDER not set for existing %s %s (%s); retrying form', kind, name, expected_gender)
                    self._close_form()
                    self._nudge_main()
                    continue
            if kind == 'infant' and dob is not None:
                if not self._fill_dob(dob):
                    log.warning('DOB update failed for existing infant %s; retrying form', name)
                    self._close_form()
                    self._nudge_main()
                    continue
            self._confirm()
            if self._wait_form(False, 4):
                self._ticked.add(name)
                log.info('EXISTING %s CONFIRMED: %s%s', kind.upper(), name, f' ({expected_gender})' if expected_gender else '')
                return True
            log.warning('Form did not close for existing %s %s (attempt %d)', kind, name, attempt)
        return False

    def _expected_gender(self, name, gender=None):
        if gender and str(gender).strip():
            return 'FEMALE' if str(gender).upper().startswith('F') else 'MALE'
        from utils.data_provider import GENDER_BY_NAME
        return GENDER_BY_NAME.get(str(name).strip().lower())

    def _tap_pencil(self, name):
        size = self.driver.get_window_size()
        for _ in range(3):
            if self._myra_open():
                self._close_myra()
            row = self._name_pos(name)
            if row is None:
                if not self._scroll_to_name(name):
                    return False
                row = self._name_pos(name)
            if row is None:
                return False
            cy = row[1]
            if cy > size['height'] * 0.62:
                self._scroll_down(0.35)
                continue
            if cy < size['height'] * 0.18:
                self._scroll_up(0.35)
                continue
            try:
                self.driver.tap([(size['width'] - 100, cy)], 60)
            except Exception:
                return False
            deadline = time.time() + 1.5
            while time.time() < deadline:
                if self._form_open():
                    return True
                if self._myra_open():
                    self._close_myra()
                    break
                time.sleep(0.05)
            else:
                self._scroll_down(0.2)
                continue
        return self._form_open()

    def _myra_open(self):
        return self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR,
                                     'new UiSelector().description("Close Myra")')) is not None

    def _close_myra(self):
        el = self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR,
                                   'new UiSelector().description("Close Myra")'))
        if el:
            self._tap(el)
            return True
        return False

    def _name_pos(self, name):
        by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{name}")')
        for el in self._find_all(by):
            try:
                if el.is_displayed():
                    r = el.rect
                    if r['height'] > 0:
                        return (r['x'] + r['width'] // 2, r['y'] + r['height'] // 2, r['y'], r['y'] + r['height'])
            except Exception:
                continue
        return None

    def _scroll_to_name(self, name):
        if self._name_pos(name) is not None:
            return True
        sel = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            'new UiScrollable(new UiSelector().resourceId("com.makemytrip:id/paxDetailsScrollableContents"))'
            f'.scrollIntoView(new UiSelector().text("{name}"))',
        )
        try:
            self.driver.find_element(*sel)
            if self._name_pos(name) is not None:
                return True
        except Exception:
            pass
        if self._scroll_to_top():
            try:
                self.driver.find_element(*sel)
                return self._name_pos(name) is not None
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
            time.sleep(0.15)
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
            for el in self._find_all(by):
                try:
                    if el.is_displayed():
                        r = el.rect
                        if r['height'] > 0:
                            bounds.setdefault(kind, (r['y'], r['y'] + r['height']))
                            break
                except Exception:
                    continue
        return bounds

    def _section_rows(self, kind):
        headers = self._header_bounds()
        if kind not in headers:
            return []
        y0 = headers[kind][1]
        later = [b[0] for k, b in headers.items() if k != kind and b[0] > y0]
        y1 = min(later) if later else None
        max_y = self.driver.get_window_size()['height'] * 0.88
        rows = []
        for el in self._find_all(PAX_NAME):
            try:
                if not el.is_displayed():
                    continue
                t = (el.text or '').strip()
                if not self._looks_like_name(t):
                    continue
                r = el.rect
                if r['height'] <= 0 or r['x'] < 40 or r['x'] > 300:
                    continue
                cy = r['y'] + r['height'] // 2
                if cy > y0 and (y1 is None or cy < y1) and cy < max_y:
                    rows.append((cy, t))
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
            time.sleep(0.15)
            return True
        except Exception:
            return False

    def _section_count(self, total):
        for el in self._find_all(PAX_COUNT):
            try:
                if not el.is_displayed():
                    continue
                m = re.match(r'(\d+)\s*/\s*(\d+)', (el.text or '').strip())
                if m and int(m.group(2)) == total:
                    return int(m.group(1))
            except Exception:
                continue
        for _, _, _, _, t in screen_text_boxes(self.driver):
            m = re.match(r'(\d+)\s*/\s*(\d+)', t)
            if m and int(m.group(2)) == total:
                return int(m.group(1))
        return None

    def _person_present(self, first, last):
        full = f'{first} {last}'.strip()
        if self._form_open():
            return False
        if self._name_pos(full) is not None:
            return True
        if self._scroll_to_name(full):
            return self._name_pos(full) is not None
        return False

    def _wait_person_added(self, first, last, timeout=10):
        full = f'{first} {last}'.strip()
        deadline = time.time() + timeout
        start = time.time()
        scrolled = False
        while time.time() < deadline:
            if not self._form_open() and self._name_pos(full) is not None:
                return True
            if not self._form_open() and not scrolled and time.time() - start > 0.6:
                scrolled = True
                self._scroll_to_name(full)
                if self._name_pos(full) is not None:
                    return True
            time.sleep(0.05)
        return not self._form_open() and self._name_pos(full) is not None

    def _open_form(self, kind):
        cta = ADD_TEXT[kind].lower()
        scrolled = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            'new UiScrollable(new UiSelector().resourceId("com.makemytrip:id/paxDetailsScrollableContents"))'
            f'.scrollIntoView(new UiSelector().text("{ADD_TEXT[kind]}"))',
        )
        for attempt in range(5):
            if self._form_open():
                return True
            if self._myra_open():
                self._close_myra()
            if self._tap_label(cta):
                if self._wait_form(True, 2):
                    return True
            else:
                try:
                    el = self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{ADD_TEXT[kind]}")'))
                    if el:
                        self._tap(el)
                except Exception:
                    continue
                try:
                    self.driver.find_element(*scrolled)
                except Exception:
                    pass
            if attempt == 1:
                self._scroll_to_top()
            self._nudge_main()
        raise AssertionError(f'Add traveller form did not open for {kind}')

    def _form_open(self):
        return self._find_displayed(CONFIRM) is not None

    def _contact_sheet_open(self):
        email = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Email")')
        return self._find_displayed(email) is not None and self._form_open()

    def _wait_form(self, open_state, timeout=5):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._form_open() == open_state:
                return True
            time.sleep(0.05)
        return self._form_open() == open_state

    def _edit_fields(self):
        try:
            return [e for e in self.driver.find_elements(*ET) if e.is_displayed()]
        except Exception:
            return []

    def _pick_gender(self, gender):
        want = 'FEMALE' if str(gender).upper().startswith('F') else 'MALE'
        other = 'MALE' if want == 'FEMALE' else 'FEMALE'
        for attempt in range(5):
            if self._gender_selected(want):
                log.info('GENDER: verified %s selected', want)
                return True
            by = (AppiumBy.ANDROID_UIAUTOMATOR,
                  f'new UiSelector().resourceId("com.makemytrip:id/gender_option").text("{want}")')
            el = self._find_displayed(by)
            if not el:
                el = self._find_displayed((AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{want}")'))
            if el:
                self._tap(el)
                deadline = time.time() + 2.5
                while time.time() < deadline:
                    if self._gender_selected(want):
                        log.info('GENDER: toggled/selected %s (attempt %s)', want, attempt + 1)
                        return True
                    time.sleep(0.1)
            # If opposite is selected, force tap wanted again.
            other_by = (AppiumBy.ANDROID_UIAUTOMATOR,
                        f'new UiSelector().resourceId("com.makemytrip:id/gender_option").text("{other}")')
            other_el = self._find_displayed(other_by)
            if other_el and not self._gender_selected(want):
                log.info('GENDER: %s currently selected, tapping %s', other, want)
            self._nudge_modal()
        log.warning('GENDER: could not verify %s selected on UI', want)
        return False

    def _gender_selected(self, want):
        by = (AppiumBy.ANDROID_UIAUTOMATOR,
              f'new UiSelector().resourceId("com.makemytrip:id/gender_option").text("{want}")')
        for el in self._find_all(by):
            try:
                if not el.is_displayed():
                    continue
                sel = (el.get_attribute('selected') or '').lower() == 'true'
                chk = (el.get_attribute('checked') or '').lower() == 'true'
                if sel or chk:
                    return True
            except Exception:
                continue
        return False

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
                time.sleep(0.1)
                try:
                    el.clear()
                except Exception:
                    pass
                el.send_keys(value)
                time.sleep(0.15)
                if self._text(el) == value:
                    return True
            except Exception:
                time.sleep(0.15)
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
            time.sleep(0.1)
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
            time.sleep(0.1)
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
                time.sleep(0.1)
                try:
                    picker.clear()
                except Exception:
                    pass
                time.sleep(0.05)
                if expected.isdigit():
                    self._type_digits(expected)
                else:
                    self._type_letters(expected)
                time.sleep(0.1)
            except Exception as e:
                log.warning('DOB picker field %d type failed: %s', index, e)
            pickers = self._number_pickers()
            if index < len(pickers) and self._picker_matches(self._text(pickers[index]), expected):
                return True
            current = self._text(pickers[index]) if index < len(pickers) else None
            log.warning('DOB picker field %d value %r != %r (attempt %d)', index, current, expected, attempt)
            time.sleep(0.1)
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
            time.sleep(0.08)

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
            time.sleep(0.1)
        return False

    def _dob_matches(self, el, dob):
        text = self._text(el)
        m = re.search(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})', text)
        if m:
            return (int(m.group(1)), int(m.group(2)), int(m.group(3))) == (dob.day, dob.month, dob.year)
        return text == f'{dob.day:02d}/{dob.month:02d}/{dob.year}'

    def _close_picker(self):
        if self._tap_label('cancel'):
            time.sleep(0.2)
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
                if self._wait_form(False, 3):
                    return True
            else:
                self._nudge_modal()
            time.sleep(0.05)
        return False

    def _email_visible(self, email):
        by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().textContains("{email.strip()}")')
        return bool(self._find_displayed(by))

    def add_contact(self, email):
        if self._email_visible(email) and not self._form_open():
            log.info('CONTACT EMAIL ALREADY PRESENT: %s', email)
            return
        for _ in range(4):
            if self._form_open():
                self._close_form()
            if self._email_visible(email):
                log.info('CONTACT EMAIL ADDED: %s', email)
                return
            if not self._tap_label('add email id'):
                self._nudge_main()
                continue
            deadline = time.time() + 3
            while time.time() < deadline and not self._contact_sheet_open():
                time.sleep(0.1)
            if not self._contact_sheet_open():
                continue
            fields = self._edit_fields()
            if not fields:
                self._close_form()
                continue
            field = fields[0]
            try:
                field.send_keys(email)
            except Exception:
                self._close_form()
                continue
            if self._text(field) != email:
                self._close_form()
                continue
            confirm = self._find_displayed(CONTACT_CONFIRM)
            if confirm:
                self._tap(confirm)
            elif not self._tap_label('confirm'):
                continue
            deadline = time.time() + 5
            while time.time() < deadline:
                if self._email_visible(email):
                    log.info('CONTACT EMAIL ADDED: %s', email)
                    return
                time.sleep(0.15)
            self._close_form()
        raise AssertionError(f'Could not add contact email {email}')

    def continue_next(self):
        self._hide_keyboard_safe()
        self._capture_footer_fare()
        for _ in range(3):
            el = self._bottom_element(self.L.CONTINUE)
            if not el:
                self._nudge_main()
                continue
            self._tap(el)
            deadline = time.time() + 6
            while time.time() < deadline:
                if not self._find_displayed(PAX_TITLE):
                    return
                if self._find_displayed(PROCEED):
                    return
                time.sleep(0.1)
        raise AssertionError('CONTINUE did not advance from traveller details')

    def _capture_footer_fare(self):
        icon = self._find_displayed((AppiumBy.ID, 'com.makemytrip:id/review_fare_footer_image'))
        if not icon:
            log.warning('Footer fare info icon not found; skipping fare capture')
            return False
        before = {t for _, _, t in self.capture_text_entries()}
        self._tap(icon)
        entries = self.capture_text_entries()
        deadline = time.time() + 2.5
        while {t for _, _, t in entries} == before and time.time() < deadline:
            time.sleep(0.1)
            entries = self.capture_text_entries()
        opened = {t for _, _, t in entries}
        if opened == before:
            log.warning('Footer fare info dialog did not open')
            return False
        self.store_details(FARE_DETAILS, 'TRAVELLER DETAILS FARE INFO', entries)
        for _ in range(3):
            if self.click_in_app_close(wait=1):
                if {t for _, _, t in self.capture_text_entries()} != opened:
                    log.info('Footer fare info stored and closed')
                    return True
                time.sleep(0.15)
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

    def _find_all(self, by):
        try:
            return self.driver.find_elements(*by)
        except Exception:
            return []

    def _find_displayed(self, by):
        for el in self._find_all(by):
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
        time.sleep(0.1)

    def _nudge_modal(self):
        s = self.driver.get_window_size()
        swipe(self.driver, s['width'] // 2, int(s['height'] * 0.60),
              s['width'] // 2, int(s['height'] * 0.42), duration_ms=250)
        time.sleep(0.1)
