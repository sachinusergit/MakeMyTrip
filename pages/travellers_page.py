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
            current = self._read_count(count_by, default)
            log.info('TRAVELLER %s: current=%s default=%s target=%s', kind.upper(), current, default, target)
            while current > default:
                self.click(sub_by)
                current -= 1
                log.info('TRAVELLER %s: decremented to %s (reset to default)', kind.upper(), current)
            while current < default:
                self.click(add_by)
                current += 1
                log.info('TRAVELLER %s: incremented to %s (reset to default)', kind.upper(), current)
            while current < target:
                self.click(add_by)
                current += 1
                log.info('TRAVELLER %s: incremented to %s', kind.upper(), current)
            while current > target:
                self.click(sub_by)
                current -= 1
                log.info('TRAVELLER %s: decremented to %s', kind.upper(), current)
            log.info('TRAVELLER %s: final=%s', kind.upper(), self._read_count(count_by, current))

        self.click(self.L.NEXT)
        log.info('TRAVELLERS: tapped NEXT (open cabin class selection)')
        self._select_premium_economy()
        self.click(self.L.DONE)
        log.info('TRAVELLERS: tapped DONE')

    def _read_count(self, by, fallback):
        try:
            return int(''.join(ch for ch in (self.visible(by, 5).text or '') if ch.isdigit()) or fallback)
        except Exception:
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
