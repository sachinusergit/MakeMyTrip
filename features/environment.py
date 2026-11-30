import time, traceback
from pathlib import Path
from utils.driver_factory import create_driver
from utils.logger import get_logger, get_error_logger

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS_PASSED = ROOT / 'screenshots' / 'passed'
SCREENSHOTS_FAILED = ROOT / 'screenshots' / 'failed'
REPORTS = ROOT / 'reports'
ALLURE = REPORTS / 'allure-results'
LOGS = ROOT / 'logs'
LOGS_ERROR = LOGS / 'error'

def _ensure_dirs():
    for p in [SCREENSHOTS_PASSED, SCREENSHOTS_FAILED, REPORTS, ALLURE, LOGS, LOGS_ERROR]:
        p.mkdir(parents=True, exist_ok=True)
    (LOGS / 'app.log').touch(exist_ok=True)
    (LOGS_ERROR / 'error.log').touch(exist_ok=True)

_ensure_dirs()
log = get_logger()
err_log = get_error_logger()

def _safe_name(text):
    return ''.join(c if c.isalnum() or c in (' ', '_', '-') else '_' for c in text)[:120].strip().replace(' ', '_')

def _capture(context, name, folder, attach_name):
    drv = getattr(context, 'driver', None)
    if not drv:
        return None
    ts = time.strftime('%Y%m%d_%H%M%S')
    path = folder / f'{_safe_name(name)}_{ts}.png'
    try:
        drv.save_screenshot(str(path))
        log.info('SCREENSHOT: %s', path)
        try:
            import allure
            from allure_commons.types import AttachmentType
            allure.attach.file(str(path), name=attach_name, attachment_type=AttachmentType.PNG)
        except Exception:
            pass
        return path
    except Exception as e:
        err_log.error('Screenshot capture failed for %s: %s', name, e)
        return None

def before_all(context):
    _ensure_dirs()
    try:
        (REPORTS / 'fare_details.txt').unlink()
    except FileNotFoundError:
        pass
    log.info('Test run started. reports=%s logs=%s screenshots=%s', REPORTS, LOGS, ROOT / 'screenshots')

def before_scenario(context, scenario):
    log.info('START SCENARIO: %s', scenario.name)
    context._step_no = 0
    context.driver = create_driver()

def after_step(context, step):
    index = getattr(context, '_step_no', 0) + 1
    context._step_no = index
    if step.status == 'failed':
        path = _capture(context, f'{index:02d}_FAIL_{step.name}', SCREENSHOTS_FAILED, f'FAILED: {step.name}')
        err_log.error('STEP FAILED: %s screenshot=%s', step.name, path)
        if step.exception:
            err_log.error('EXCEPTION: %s\n%s', step.name, ''.join(traceback.format_exception(type(step.exception), step.exception, step.exception.__traceback__)))
    elif step.status == 'passed':
        _capture(context, f'{index:02d}_PASS_{step.name}', SCREENSHOTS_PASSED, f'PASSED: {step.name}')

def after_scenario(context, scenario):
    status = str(scenario.status).lower()
    if 'passed' in status:
        _capture(context, f'PASS_{scenario.name}', SCREENSHOTS_PASSED, f'PASSED: {scenario.name}')
    elif 'failed' in status:
        _capture(context, f'FAIL_SCENARIO_{scenario.name}', SCREENSHOTS_FAILED, f'FAILED SCENARIO: {scenario.name}')
    log.info('END SCENARIO: %s status=%s', scenario.name, scenario.status)
    drv = getattr(context, 'driver', None)
    if drv:
        try: drv.quit()
        except Exception as e: err_log.error('Driver quit failed: %s', e)
