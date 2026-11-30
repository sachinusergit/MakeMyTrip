from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.interaction import POINTER_TOUCH
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.common.actions.mouse_button import MouseButton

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
