import subprocess

from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.options.ios import XCUITestOptions
from utils.config import load_config, load_caps
from utils.logger import get_logger

log = get_logger()


def _adb(udid, *args, timeout=15):
    try:
        result = subprocess.run(['adb', '-s', udid, *args], capture_output=True, text=True, timeout=timeout)
        if result.returncode != 0:
            log.warning('adb %s failed: %s', ' '.join(args), (result.stderr or result.stdout).strip()[:200])
        return result.returncode == 0
    except Exception as e:
        log.warning('adb %s failed: %s', ' '.join(args), e)
        return False


def _prepare_android_device(caps):
    udid = caps.get('appium:udid') or caps.get('udid')
    if not udid:
        return
    _adb(udid, 'shell', 'input', 'keyevent', 'KEYCODE_WAKEUP')
    _adb(udid, 'shell', 'wm', 'dismiss-keyguard')
    _adb(udid, 'shell', 'svc', 'power', 'stayon', 'true')
    log.info('Device %s: wake + keyguard dismiss + stay-on applied', udid)


def create_driver():
    cfg = load_config()
    platform = cfg['platform']
    caps = load_caps(platform)
    url = cfg['appium_server_url']
    if platform == 'ios':
        options = XCUITestOptions().load_capabilities(caps)
    else:
        _prepare_android_device(caps)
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
