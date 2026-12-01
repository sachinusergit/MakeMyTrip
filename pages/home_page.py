import calendar
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from appium.webdriver.common.appiumby import AppiumBy
from pages.base_page import BasePage
from utils.logger import get_logger
from utils.waits import swipe

log = get_logger()

class HomePage(BasePage):
    def is_loaded(self):
        self.dismiss_popups()
        self._close_overlays()
        for _ in range(3):
            if self.exists(self.L.SEARCH_BUTTON, 3):
                self.ensure_round_trip()
                return True
            if self.exists(self.L.FLIGHTS_TILE, 5):
                try:
                    self.click(self.L.FLIGHTS_TILE)
                except Exception as e:
                    log.warning('Flights tile tap failed: %s', e)
            self.dismiss_popups()
            self._close_overlays()
        if self.exists(self.L.SEARCH_BUTTON, 10):
            self.ensure_round_trip()
            return True
        return False

    def ensure_round_trip(self):
        round_trip = getattr(self.L, 'ROUND_TRIP', None)
        if not round_trip:
            return True
        if self.exists(round_trip, 2):
            log.info('ROUND TRIP already selected/visible')
            return True
        for _ in range(3):
            try:
                self.click(round_trip)
            except Exception as e:
                log.warning('ROUND TRIP tap failed: %s', e)
            if self.exists(round_trip, 2):
                log.info('ROUND TRIP selected')
                return True
            self.dismiss_popups()
        log.warning('ROUND TRIP option not confirmed; continuing on current search form')
        return False

    def _close_overlays(self):
        for label in ('Select Travellers & Class', 'Select Departure Date', 'Select Return Date'):
            by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{label}")')
            try:
                if not self.exists(by, 0.3):
                    continue
            except Exception:
                continue
            for cand in (
                (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().resourceId("com.makemytrip:id/iv_back")'),
                (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionMatches("(?i)^(close|back|navigate up)$")'),
                (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().resourceIdMatches(".*(iv_back|iv_close|btn_close).*" )'),
            ):
                try:
                    if self.exists(cand, 0.5):
                        self.click(cand)
                        self.await_label_gone(label.lower(), 1.5)
                        break
                except Exception:
                    continue
            else:
                log.warning('Could not close overlay "%s" via in-app control', label)

    def open_departure_calendar(self):
        self._selecting = 'departure'
        self.click(self.L.FROM_DATE_LAYOUT)
        try:
            self.visible((AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().resourceId("com.makemytrip:id/rvCalendarMonth")'), 5)
        except Exception:
            pass

    def open_return_calendar(self):
        self._selecting = 'return'
        if self._calendar_header_contains('Return'):
            return
        cal_return = getattr(self.L, 'CAL_RETURN', None)
        if cal_return and self.exists(cal_return, 2):
            self.click(cal_return)
        else:
            self.click(self.L.TO_DATE_LAYOUT)

    def _calendar_header_contains(self, text):
        try:
            el = self.driver.find_element(AppiumBy.ID, 'com.makemytrip:id/tv_header')
            return text.lower() in (el.text or '').lower()
        except Exception:
            return False

    def open_travellers(self):
        self.click(self.L.TRAVELLERS_CELL)

    def search_flights(self):
        for attempt in range(1, 4):
            try:
                if self.exists(self.L.SEARCH_BUTTON, 5):
                    self.click(self.L.SEARCH_BUTTON)
                    return
            except Exception as e:
                log.warning('Search tap attempt %d failed: %s', attempt, e)
            self.dismiss_popups()
            self._close_overlays()
            time.sleep(0.1)
        self.click(self.L.SEARCH_BUTTON)

    def select_date(self, day, month, year):
        target = self._as_date(day, month, year)
        if self.cfg['platform'] == 'ios':
            desc = f"{target.day} {calendar.month_abbr[target.month].upper()} {target.year}"
            self.click((AppiumBy.IOS_PREDICATE, f"label CONTAINS '{desc}'"))
            return
        mode = getattr(self, '_selecting', 'departure')
        self._tap_calendar_date(target)
        if not self._date_selected(target, mode):
            self._tap_calendar_date(target)
            if not self._date_selected(target, mode):
                raise AssertionError(f'Calendar date {target} not selected')
        log.info('Selected calendar date: %s', target.isoformat())

    def tap_done(self):
        if self.exists(self.L.DONE, 3):
            self.click(self.L.DONE)
        else:
            log.info('Calendar already closed; DONE not needed')

    def _date_selected(self, target, mode):
        rid = 'tvRetDate' if mode == 'return' else 'tvDepDate'
        try:
            text = (self.driver.find_element(AppiumBy.ID, f'com.makemytrip:id/{rid}').text or '').strip()
        except Exception:
            return False
        parts = text.replace(',', '').split()
        if len(parts) < 2:
            return False
        try:
            day = int(parts[0])
        except ValueError:
            return False
        return day == target.day and parts[1].lower()[:3] == calendar.month_abbr[target.month].lower()

    @staticmethod
    def _as_date(day, month, year):
        if isinstance(month, str):
            month_num = list(calendar.month_abbr).index(month.strip().capitalize()[:3])
        else:
            month_num = int(month)
        return date(int(year), month_num, int(day))

    def _tap_calendar_date(self, target):
        prefix = f"{target.day} {calendar.month_abbr[target.month].upper()} {target.year}"
        by = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().descriptionContains("{prefix}")')
        mode = getattr(self, '_selecting', 'departure')
        height = self.driver.get_window_size()['height']
        visible_bottom = int(height * 0.85)
        for _ in range(24):
            state = self._calendar_state()
            rv_top = state['rv'][1] if state and state['rv'] else int(height * 0.28)
            rects = []
            for el in self.driver.find_elements(*by):
                try:
                    desc = (el.get_attribute('content-desc') or '').strip()
                    if not desc.startswith(prefix + ' '):
                        continue
                    rect = el.rect
                    if rect['height'] > 0:
                        rects.append(rect)
                except Exception:
                    continue
            for rect in rects:
                if rect['y'] >= rv_top and rect['y'] + rect['height'] <= visible_bottom:
                    x = rect['x'] + rect['width'] // 2
                    y = rect['y'] + rect['height'] // 2
                    self.driver.tap([(x, y)], 120)
                    deadline = time.time() + 3
                    while time.time() < deadline:
                        if self._date_selected(target, mode):
                            return
                        time.sleep(0.15)
                    break
            if rects:
                if min(r['y'] for r in rects) < rv_top + 20:
                    self._scroll_calendar(later=False)
                else:
                    self._scroll_calendar(later=True)
                continue
            months = state['months'] if state else []
            if months:
                first = (months[0]['year'], months[0]['month'])
                last = (months[-1]['year'], months[-1]['month'])
                if (target.year, target.month) < first:
                    self._scroll_calendar(later=False)
                    continue
                if (target.year, target.month) > last:
                    self._scroll_calendar(later=True)
                    continue
            self._scroll_calendar(later=True)
        raise AssertionError(f'Calendar date {prefix} not reachable')

    def _scroll_calendar(self, later=True):
        size = self.driver.get_window_size()
        x = int(size['width'] / 2)
        near = int(size['height'] * 0.31)
        far = int(size['height'] * 0.76)
        before = self._calendar_state()
        if later:
            swipe(self.driver, x, far, x, near)
        else:
            swipe(self.driver, x, near, x, far)
        deadline = time.time() + 1.5
        while time.time() < deadline:
            if self._calendar_state() != before:
                return
            time.sleep(0.15)

    def _calendar_state(self):
        try:
            root = ET.fromstring(self.driver.page_source)
        except Exception:
            return None
        elements = list(root.iter())
        parents = {child: parent for parent in elements for child in parent}
        rv = next((e for e in elements if (e.get('resource-id') or '').endswith('rvCalendarMonth')), None)
        if rv is None:
            return None
        rv_bounds = self._bounds(rv)
        visible_top = rv_bounds[1] if rv_bounds else 0
        visible_bottom = int(self.driver.get_window_size()['height'] * 0.85)
        months = []
        seen = set()
        for node in elements:
            if not (node.get('resource-id') or '').endswith('tv_month'):
                continue
            bounds = self._bounds(node)
            if not bounds or bounds[3] <= visible_top or bounds[1] >= visible_bottom:
                continue
            try:
                month_num = list(calendar.month_name).index((node.get('text') or '').strip())
            except ValueError:
                continue
            parent = parents.get(node)
            year_node = next((d for d in parent.iter() if (d.get('resource-id') or '').endswith('tv_year')), None) if parent is not None else None
            try:
                year_num = int((year_node.get('text') or '').strip()) if year_node is not None else None
            except ValueError:
                year_num = None
            if year_num is None or (year_num, month_num) in seen:
                continue
            seen.add((year_num, month_num))
            months.append({'year': year_num, 'month': month_num, 'bounds': bounds})
        months.sort(key=lambda m: m['bounds'][1])
        return {'rv': rv_bounds, 'months': months}

    @staticmethod
    def _bounds(node):
        match = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds') or '')
        if not match:
            return None
        return tuple(int(v) for v in match.groups())
