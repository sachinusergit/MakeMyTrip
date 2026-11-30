from pages.base_page import BasePage

class TravellersPage(BasePage):
    def set_travellers(self, adults=2, children=3, infants=1):
        rows = (
            ('SUB_ADULT', 'ADD_ADULT', 'ADULT_COUNT', adults),
            ('SUB_CHILD', 'ADD_CHILD', 'CHILD_COUNT', children),
            ('SUB_INFANT', 'ADD_INFANT', 'INFANT_COUNT', infants),
        )
        for sub_name, add_name, count_name, target in rows:
            sub_by = getattr(self.L, sub_name, None)
            add_by = getattr(self.L, add_name, None)
            count_by = getattr(self.L, count_name, None)
            if not (sub_by and add_by and count_by):
                if add_by and target > 1:
                    for _ in range(target - 1):
                        self.click(add_by)
                continue
            current = int(self.visible(count_by).text)
            while current > target:
                self.click(sub_by); current -= 1
            while current < target:
                self.click(add_by); current += 1
        self.click(self.L.NEXT)
        self.click(self.L.PREMIUM_ECONOMY)
        self.click(self.L.DONE)
