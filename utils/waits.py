import html
import re

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.interaction import POINTER_TOUCH
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.common.actions.mouse_button import MouseButton

NODE_TEXT_RE = re.compile(r'<[A-Za-z][^>]*?text="([^"]+)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')


def _screen_bounds(driver):
    try:
        size = driver.get_window_size()
        return size['width'], size['height']
    except Exception:
        return 1080, 2400


def screen_labels(driver):
    labels = {}
    try:
        src = driver.page_source
    except Exception:
        return labels
    w, h = _screen_bounds(driver)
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


def screen_text_entries(driver):
    entries = []
    try:
        src = driver.page_source
    except Exception:
        return entries
    w, h = _screen_bounds(driver)
    seen = set()
    for m in NODE_TEXT_RE.finditer(src):
        t = html.unescape(m.group(1)).strip()
        if not t or len(t) > 200 or t in seen:
            continue
        x1, y1, x2, y2 = (int(m.group(i)) for i in range(2, 6))
        if x2 <= x1 or y2 <= y1:
            continue
        if y2 <= 0 or y1 >= h or x2 <= 0 or x1 >= w:
            continue
        seen.add(t)
        entries.append((y1, x1, t))
    entries.sort()
    return entries

def wait_visible(driver, by, timeout=20):
    return WebDriverWait(driver, timeout).until(EC.visibility_of_element_located(by))

def wait_clickable(driver, by, timeout=20):
    return WebDriverWait(driver, timeout).until(EC.element_to_be_clickable(by))

def click(driver, by, timeout=20):
    wait_clickable(driver, by, timeout).click()

def type_text(driver, by, value, timeout=20):
    el = wait_visible(driver, by, timeout)
    el.clear()
    el.send_keys(value)

def exists(driver, by, timeout=5):
    try:
        wait_visible(driver, by, timeout)
        return True
    except Exception:
        return False

def swipe(driver, start_x, start_y, end_x, end_y, duration_ms=400, steps=10):
    touch = PointerInput(POINTER_TOUCH, 'finger')
    builder = ActionBuilder(driver, mouse=touch)
    builder.pointer_action.move_to_location(int(start_x), int(start_y))
    builder.pointer_action.pointer_down(MouseButton.LEFT)
    for i in range(1, steps + 1):
        x = start_x + (end_x - start_x) * i / steps
        y = start_y + (end_y - start_y) * i / steps
        builder.pointer_action.move_to_location(int(x), int(y))
        builder.pointer_action.pause(duration_ms / 1000 / steps)
    builder.pointer_action.pointer_up(MouseButton.LEFT)
    builder.perform()
