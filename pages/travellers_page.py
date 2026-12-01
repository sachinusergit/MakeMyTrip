from pages.base_page import BasePage
from utils.logger import get_logger

log = get_logger()


class TravellersPage(BasePage):
    DEFAULTS = {'adult': 1, 'child': 0, 'infant': 0}

    def set_travellers(self, adults=2, children=3, infants=1):
        rows = (
            ('adult', 'SUB_ADULT', 'ADD_ADULT', 'ADULT_COUNT', adults),
            ('child', 'SUB_CHILD', 'ADD_CHILD', 'CHILD_COUNT', children),
            ('infant', 'SUB_INFANT', 'ADD_INFANT', 'INFANT_COUNT', infants),
        )
        for kind, sub_name, add_name, count_name, target in rows:
            sub_by = getattr(self.L, sub_name, None)
            add_by = getattr(self.L, add_name, None)
            count_by = getattr(self.L, count_name, None)
            default = self.DEFAULTS[kind]
            if not (sub_by and add_by and count_by):
                log.warning('TRAVELLER %s: counter locators missing; best-effort', kind.upper())
                for i in range(max(0, target - default)):
                    if add_by:
                        self.click(add_by)
                        log.info('TRAVELLER %s: increment tap %s (fallback)', kind.upper(), i + 1)
                continue

            current = self._read_count(count_by, None)
            log.info('TRAVELLER %s: read=%s default=%s target=%s (visible reset+increment)', kind.upper(), current, default, target)

            # Always reset to default visibly, then increment to target visibly.
            # Do not trust pre-selected/persisted values.
            for _ in range(12):
                current = self._read_count(count_by, None)
                if current is None or current <= default:
                    break
                self.click(sub_by)
                after = self._read_count(count_by, current - 1 if current is not None else default)
                log.info('TRAVELLER %s: decrement %s -> %s (reset to default)', kind.upper(), current, after)
                current = after

            for _ in range(12):
                current = self._read_count(count_by, default)
                if current >= default:
                    break
                self.click(add_by)
                after = self._read_count(count_by, current + 1)
                log.info('TRAVELLER %s: increment %s -> %s (reach default)', kind.upper(), current, after)

            for _ in range(12):
                current = self._read_count(count_by, default)
                if current >= target:
                    break
                self.click(add_by)
                after = self._read_count(count_by, current + 1)
                log.info('TRAVELLER %s: increment %s -> %s (towards target)', kind.upper(), current, after)

            for _ in range(12):
                current = self._read_count(count_by, target)
                if current <= target:
                    break
                self.click(sub_by)
                after = self._read_count(count_by, current - 1)
                log.info('TRAVELLER %s: decrement %s -> %s (towards target)', kind.upper(), current, after)

            final = self._read_count(count_by, None)
            log.info('TRAVELLER %s: final=%s target=%s', kind.upper(), final, target)
            if final != target:
                log.warning('TRAVELLER %s: final %s != target %s; retrying explicit taps', kind.upper(), final, target)
                # Explicit fallback: force from default by extra taps (visible)
                cur = self._read_count(count_by, default)
                while cur > default:
                    self.click(sub_by)
                    cur = self._read_count(count_by, cur - 1)
                while cur < target:
                    self.click(add_by)
                    cur = self._read_count(count_by, cur + 1)
                log.info('TRAVELLER %s: final-after-retry=%s', kind.upper(), self._read_count(count_by, cur))

        self.click(self.L.NEXT)
        log.info('TRAVELLERS: tapped NEXT (open cabin class selection)')
        self._select_cabin_premium_economy_visible()
        self.click(self.L.DONE)
        log.info('TRAVELLERS: tapped DONE')

    def _select_cabin_premium_economy_visible(self):
        premium = getattr(self.L, 'PREMIUM_ECONOMY', None)
        business = getattr(self.L, 'BUSINESS', None)
        # If Premium Economy is already selected by app state, make change visible:
        # tap Business first, then tap Premium Economy (2nd option) again.
        if premium and self._is_selected(premium):
            log.info('CABIN: Premium Economy already selected by app; making visible change')
            if business and self._tap_locator(business, 'Business', 3):
                self.await_labels_change([], 1.5)
            self._tap_locator(premium, 'Premium Economy', 4, required=True)
            return
        # Otherwise select Premium Economy explicitly.
        self._tap_locator(premium, 'Premium Economy', 4, required=True)

    def _tap_locator(self, by, label, attempts=3, required=False):
        if not by:
            if required:
                raise AssertionError(f'{label} locator missing')
            log.warning('CABIN: %s locator missing', label)
            return False
        for attempt in range(1, attempts + 1):
            try:
                el = self.visible(by, 4)
                el.click()
                log.info('CABIN: tapped %s (attempt %s)', label, attempt)
                return True
            except Exception as e:
                log.warning('CABIN: tap %s failed attempt %s: %s', label, attempt, e)
                self.dismiss_popups()
        if required:
            raise AssertionError(f'Could not select {label} cabin class')
        return False

    def _is_selected(self, by):
        try:
            el = self.driver.find_element(*by)
            checked = (el.get_attribute('checked') or '').lower()
            selected = (el.get_attribute('selected') or '').lower()
            return checked == 'true' or selected == 'true'
        except Exception:
            return False

    def _read_count(self, by, fallback=None):
        try:
            text = self.visible(by, 5).text or ''
            digits = ''.join(ch for ch in text if ch.isdigit())
            if digits:
                return int(digits)
        except Exception as e:
            log.warning('TRAVELLER count read failed: %s', e)
        return fallback

    def _select_premium_economy(self):
        by = getattr(self.L, 'PREMIUM_ECONOMY', None)
        if not by:
            log.warning('CABIN: PREMIUM_ECONOMY locator missing')
            return
        for attempt in range(3):
            try:
                el = self.visible(by, 5)
                el.click()
                log.info('CABIN: selected Premium Economy (2nd option) attempt=%s', attempt + 1)
                return
            except Exception:
                try:
                    self.click(by)
                    log.info('CABIN: selected Premium Economy via click attempt=%s', attempt + 1)
                    return
                except Exception as e:
                    log.warning('CABIN: Premium Economy select attempt %s failed: %s', attempt + 1, e)
                    self.dismiss_popups()
        raise AssertionError('Could not select Premium Economy cabin class')
