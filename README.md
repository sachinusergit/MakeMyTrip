# MakeMyTrip BDD (Python, Behave + Appium)

End-to-end Android flight-booking suite for the MakeMyTrip app (Behave + Appium/UiAutomator2).

## Run locally
```bat
cd C:\Users\sachi\IdeaProjects\AI-Augumented\legacy\makemytrip-bdd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
run_tests.cmd android @mmt
```
Requires Appium at `http://127.0.0.1:4723` (override with `APPIUM_URL`), an Android device/emulator with the MakeMyTrip app installed (override udid with `MMT_DEVICE_UDID`).

## CI (GitHub Actions)
Workflow: `.github/workflows/android-bdd.yml`, runs on a **self-hosted Windows runner**.

GitHub-hosted runners cannot execute this suite: it drives the real MakeMyTrip app on a physical
device (app not part of this repo) against live airline inventory.

Runner prerequisites:
- Windows x64 self-hosted runner (labels: `self-hosted`, `Windows`, `X64`)
- Python 3.11+
- Appium 2.x (`npm i -g appium && appium driver install uiautomator2`)
- Android device/emulator connected via `adb devices` with the MakeMyTrip app installed
- Device unlocked (no secure PIN/pattern lock); the suite wakes it and keeps the screen on via adb

The workflow installs dependencies into `.venv`, starts Appium if it is not already running,
verifies a device is connected, runs `run_tests.cmd android @mmt`, and uploads
`reports/`, `screenshots/` and `logs/` as build artifacts.

## Artifacts (all inside the project root)
- `logs/app.log` - normal execution/app logs
- `logs/error/error.log` - error/failure logs
- `logs/soldout.log`, `logs/toasts.log` - business-outcome captures
- `screenshots/passed/` - per-step passed screenshots + sold-out evidence
- `screenshots/failed/` - per-step failed screenshots
- `reports/cucumber.json` - Cucumber/Behave JSON report
- `reports/cucumber-report.html`, `reports/extent-report.html` - generated HTML reports
- `reports/payment_details.txt`, `reports/payment_page.png` - payment-page capture
- `reports/allure-results/` - Allure raw results (`allure serve reports/allure-results`)

## Notes
- Run from the project root so relative paths resolve correctly.
- `features/steps` is a junction to the root `steps/` directory (behave requirement). Recreate it with
  `mklink /J features\steps steps` if missing (the CI workflow does this automatically).
- Sold-out fare rechecks and payment-page reach are terminal PASS outcomes (see `AGENTS.md`).
