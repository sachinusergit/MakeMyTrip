from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.options.ios import XCUITestOptions
from utils.config import load_config, load_caps

def create_driver():
    cfg = load_config()
    platform = cfg['platform']
    caps = load_caps(platform)
    url = cfg['appium_server_url']
    if platform == 'ios':
        options = XCUITestOptions().load_capabilities(caps)
    else:
        options = UiAutomator2Options().load_capabilities(caps)
    driver = webdriver.Remote(url, options=options)
    if platform != 'ios':
        driver.update_settings({
            'waitForIdleTimeout': 0,
            'actionAcknowledgmentTimeout': 0,
            'animationCoolOffTimeout': 0,
            'keyInjectionDelay': 0,
            'enableMultiWindows': True,
        })
    return driver
