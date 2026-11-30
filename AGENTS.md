# MakeMyTrip BDD - Persistent Requirements

These requirements must always be honored when working on or running this project.

## Test data requirements
1. Departure and return dates MUST be generated dynamically on every run and must be different from the previous run's dates. Never hardcode dates in feature files.
   - Implementation: `utils/dates.py` -> `next_trip_dates()`; last used dates persisted in `logs/last_dates.json`.
   - Keep both dates within the next ~3 months (currently Dec 2026 - Feb 2027). Dates beyond Feb 2027 return no flights / app technical error.
2. After searching, wait for flight availability to load (it can take a while on a real device). Only treat the result as empty after a long poll (up to 90s) and when the app itself shows a "no flights" state.
   - If no flight cards are shown, generate new (different) departure/return dates, select them again and re-run the search.
   - Retry up to 4 date attempts before failing the scenario.

## Traveller data (from C:\Users\sachi\Downloads\data.xlsx)
3. Traveller data source: `config/config.yaml -> traveller_data_file` (default `C:/Users/sachi/Downloads/data.xlsx`, Sheet1 columns Adults / childs / Infants).
   - Adults: Aman sharma, Raj Thakur (2)
   - Children: Riya saxena, Om birla, Sita kapoor (3)
   - Infants: Rajeshwar sisodia (1 required) + kiran raj (EXTRA, expected rejection attempt)
   - Email: `reverify.mmt@mailinator.com` (config `traveller.email`).
   - Genders alternate MALE/FEMALE per row. Implementation: `utils/data_provider.py -> get_travellers()`.
4. Travellers must be set to exact counts (subtract/add per row to reach 2 adults / 3 children / 1 infant); never only add, since app state persists between runs.
5. Fill ALL travellers (adults, then children, then infants) and the email contact BEFORE tapping the footer CONTINUE on the traveller details page. Never clear/retype already-entered names; verify by name presence, not by counters.
6. Infant DOB must be a random date inside the valid infant window (approx. 20-690 days ago; app allows "15 days - 2 Yrs"). Use the date picker (`android:id/numberpicker_input`).
7. Extra infant (kiran raj) MUST NOT fail the scenario: tap "+ ADD NEW INFANT", capture the warning/toast (Toast widgets + before/after visible-text diff), store it in `logs/toasts.log` and `reports/toasts/`, close the form if it opened, then continue.
8. Contact email on the "Contact information" sheet:
   - Tap "Add Email ID"; the sheet shows Email (`com.makemytrip:id/et_passport_number`) + mobile + CONFIRM (`com.makemytrip:id/contact_details_confirm_cta`).
   - Set the email with `element.send_keys(email)` WITHOUT tapping the field first. Tapping the field opens the IME, and `driver.hide_keyboard()` / BACK / ESC all dismiss the sheet and lose the email.
   - Tap CONFIRM by id (`contact_details_confirm_cta`) and verify the email text appears on the page.

## Verified end-to-end flow (last successful live run)
1. Launch app -> dismiss every promo/popup overlay (home "Travel Ka Muhurat Sale / EXPLORE OFFERS" etc.) -> tap "Flights" tile -> flight search form.
2. Select dynamically generated departure/return dates via calendar accessibility descriptions (`"15 FEB 2027 Tap to select"`); departure selection auto-switches to return mode.
3. Set travellers to exact counts 2 adults / 3 children / 1 infant; select Premium Economy; tap search.
4. Wait for flight cards (up to 90s; retry with new dates up to 4 times only if the app shows a real "no flights" state). Results: explore departure cards, switch to RETURN tab, swipe cards; open View Experience, tap ALL / CABIN SEATING / MEALS footer tabs, return via in-app back arrow; tap BOOK.
5. "Flight details & Fare options": toggle "View/Hide Flight details" (tap small arrow), scroll the sheet, select Premium Flex radio for ONWARD then RETURN, verify footer total increased; tap fare-info icon (`review_fare_footer_image`) and close via in-app close; CONTINUE; verify policy; CONTINUE to trip details.
6. Traveller details page (wait for `com.makemytrip:id/paxTitle` or "Add Email ID"): add adults -> children -> infants from data.xlsx; DOB picker for infant; extra-infant attempt is non-fatal (capture + store warning).
7. Add email via the contact sheet (see rule 8), verify it is displayed in "Booking details will be sent to".
8. Tap the bottom-most footer CONTINUE. A "Trip Secure" insurance page may appear: tap "Book without Trip Secure". Then keep pressing CONTINUE through subsequent pages.
9. Seat-selection dialog: tap "No, Let Me Choose". Any other additional popup/upsell: discard via its decline/skip/close control.
10. Add-ons page (tabs Seats / Meals / Baggage / Cabs / Addons): when the footer "PROCEED TO PAYMENT" is visible, STOP clicking - this is the goal state of the "continue until proceed to pay" step.
11. When proceeding: tap "PROCEED TO PAYMENT". A "Please wait - while we recheck fares with the airline" modal appears; wait up to 90s.
12. "Are you sure you want to miss free meal?" dialog: tap "Continue" (NOT "No, Select Meal"). Then the "Review trip details" page appears: scroll down a bit, then tap footer "Confirm & continue".
13. After the second fare recheck, the payment page appears (UPI / Credit-Debit Card / Net Banking / Wallets / Pay Now). Capture the screenshot and store all visible payment-page details (amounts, route, dates, traveller summary, payment options) to `reports/payment_details.txt` + `reports/payment_page.png`; the scenario passes and stops.
14. If a "Sold out!" dialog appears after a fare recheck: capture and store the message (`logs/soldout.log` + screenshot in `screenshots/passed/`), tap Okay, and stop the flow successfully (do not retry inside the same flow). This is an expected terminal PASS outcome - the scenario must NOT fail, and reports must show it as passed with a "Sold out!" business-outcome note.
    - Implementation: `pages/review_payment_page.py -> _handle_sold_out()`.

## Navigation / interaction rules
15. NEVER call `driver.back()` / `self.back()` on your own ("self back"). Always use the app's own visible controls (in-app back arrow, MODIFY SEARCH, close/X, CLOSE/GOT IT buttons) for navigation or dismissing screens.
16. Retry the step that failed (locally, at that step) instead of resetting/restarting the whole flow. UI interactions must be flakiness-free: verify each action's effect and re-attempt the same action if the expected state was not reached.
17. Dismiss every promo/popup overlay that blocks the UI before interacting with screens (e.g. the home "Travel Ka Muhurat Sale / EXPLORE OFFERS" bottom sheet, permission prompts, upsell sheets).
    - Implementation: `BasePage.dismiss_popups()`; promo overlays are dismissed by tapping the scrim outside the sheet.
18. The app opens on the new home page. The flight search form is reached by tapping the "Flights" tile (`com.makemytrip:id/container` with text `Flights`); the legacy `search_button_flat` only exists on the flight search form.
19. Calendar date cells are exposed as accessibility descriptions like `"15 FEB 2027 Tap to select"`. Select dates via `descriptionContains("<d> <MON> <YYYY>")`, scrolling the month list when the target month is off-screen.
20. Selecting a departure date automatically switches the calendar to return-date mode.
21. The "Flight details & Fare options" sheet is scrollable (`android.view.View` scrollable). Fare cards (Premium Value / Premium Flex) are off-screen initially: use `UiScrollable.scrollIntoView` then tap the card by coordinates. Fare selection is verified by the footer total increasing.
22. On results: explore departure cards (scroll), switch to RETURN tab, swipe return cards right-to-left to browse. Click an available flight card / View Experience CTA to open Flight Experience. On Flight Experience: scroll down, click footer tabs ALL, CABIN SEATING, MEALS one by one, then return via in-app back arrow. After verifying experience, click BOOK on header right (book_button_lock). Never go back before booking.
23. After BOOK, "Flight details & Fare options" page opens. "View Flight details" has a small arrow down - tap it to expand details, tap again to hide. Scroll down in the sheet and select "Premium Flex" radio button for ONWARD tab, then switch to RETURN tab and select Premium Flex radio. Radio button is a clickable RadioButton near the Premium Flex text.
24. Footer has an i/fare-info icon (review_fare_footer_image) - tap it to verify fare breakup/details inside; close via in-app close control. Then tap CONTINUE. Keep tapping CONTINUE through subsequent pages until "PROCEED TO PAYMENT" is visible. No self-back.

## Environment / tooling notes
25. Run Appium locally at `http://127.0.0.1:4723`, then run `run_tests.cmd android @mmt`.
26. Artifacts: `reports/cucumber.json`, `reports/cucumber-report.html`, `reports/extent-report.html`, `reports/allure-results/`, `reports/payment_details.txt`, `reports/payment_page.png`, `logs/app.log`, `logs/error/error.log`, `logs/toasts.log`, `logs/soldout.log`, `reports/toasts/`, `screenshots/passed`, `screenshots/failed`.
    - Passed-step screenshots: `screenshots/passed/<nn>_PASS_<step>_<ts>.png`; failed-step screenshots: `screenshots/failed/<nn>_FAIL_<step>_<ts>.png` (captured automatically in `features/environment.py`).
    - Sold-out dialog screenshots go to `screenshots/passed` (no separate soldout folder).
    - HTML reports are generated after every run by `tools/make_reports.py` (invoked from `run_tests.cmd`).
27. Appium-Python-Client 4.1.0 `driver.swipe(..., duration>0)` is broken (drops the pointer-down, nothing scrolls). Use `utils/waits.py -> swipe()` instead.
28. Project text files must be saved without a UTF-8 BOM (behave/configparser fail on BOM).
29. `features/steps` is a junction pointing to the root `steps/` directory (behave expects steps under the features base dir).
30. UiAutomator2 fast settings in `utils/driver_factory.py` are REQUIRED (waitForIdleTimeout=0, actionAcknowledgmentTimeout=0, animationCoolOffTimeout=0, keyInjectionDelay=0, enableMultiWindows=True). Without them every find takes ~11s and the traveller step looks stuck.
31. NEVER call `driver.hide_keyboard()` while a modal/bottom sheet is open (it sends BACK and dismisses the sheet). Only hide IME via typing flow that does not need it; for the email sheet use send_keys without tapping the field (rule 8).
32. Stale Appium sessions can crash UiAutomator2 instrumentation on the next run: after interrupted runs, DELETE leftover sessions / quit drivers before re-running.
33. Unattended/CI runs MUST keep the device display awake. `utils/driver_factory.py -> _prepare_android_device()` runs `adb -s <udid> shell input keyevent KEYCODE_WAKEUP`, `wm dismiss-keyguard`, and `svc power stayon true` before creating the Appium session. Without this the phone screen turns off, screenshots are black, and UI steps time out (observed on the first CI run). The device must not have a secure (PIN/pattern) lock, and it must stay connected via adb during the run.
34. CI: `.github/workflows/android-bdd.yml` runs on a self-hosted Windows runner (labels `self-hosted, Windows, X64`) because the suite drives the real MakeMyTrip app on a physical device. The workflow creates the `features/steps` junction, installs deps into `.venv`, starts Appium if needed, verifies `adb devices`, runs `run_tests.cmd android @mmt`, and uploads `reports/`, `screenshots/`, `logs/` artifacts. Env overrides: `APPIUM_URL`, `MMT_DEVICE_UDID`.
