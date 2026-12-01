import html
import re

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.interaction import POINTER_TOUCH
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.common.actions.mouse_button import MouseButton

TAG_RE = re.compile(r'<[A-Za-z][^>]*>')
ATTR_TEXT_RE = re.compile(r'\btext="([^"]*)"')
ATTR_DESC_RE = re.compile(r'\bcontent-desc="([^"]*)"')
ATTR_BOUNDS_RE = re.compile(r'\bbounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')


def _screen_bounds(driver):
    try:
        size = driver.get_window_size()
        return size['width'], size['height']
    except Exception:
        return 1080, 2400


def _screen_boxes(driver):
    boxes = []
    try:
        src = driver.page_source
    except Exception:
        return boxes
    w, h = _screen_bounds(driver)
    for m in TAG_RE.finditer(src):
        tag = m.group(0)
        b = ATTR_BOUNDS_RE.search(tag)
        if not b:
            continue
        t = ATTR_TEXT_RE.search(tag)
        label = t.group(1) if t else ''
        if not label.strip():
            d = ATTR_DESC_RE.search(tag)
            label = d.group(1) if d else ''
        label = html.unescape(label).strip()
        if not label:
            continue
        x1, y1, x2, y2 = (int(b.group(i)) for i in range(1, 5))
        if x2 <= x1 or y2 <= y1:
            continue
        if y2 <= 0 or y1 >= h or x2 <= 0 or x1 >= w:
            continue
        boxes.append((x1, y1, x2, y2, label))
    return boxes


def screen_text_boxes(driver):
    return _screen_boxes(driver)


def screen_labels(driver):
    labels = {}
    for x1, y1, x2, y2, label in _screen_boxes(driver):
        labels.setdefault(label, ((x1 + x2) // 2, (y1 + y2) // 2))
    return labels


def screen_text_entries(driver):
    entries = []
    seen = set()
    for x1, y1, x2, y2, t in _screen_boxes(driver):
        if not t or len(t) > 200 or t in seen:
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
