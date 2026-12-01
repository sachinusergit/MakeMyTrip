import os
from pathlib import Path
from behave import given, when, then
from pages.home_page import HomePage
from pages.travellers_page import TravellersPage
from pages.results_page import ResultsPage
from pages.booking_page import BookingPage
from pages.traveller_details_page import TravellerDetailsPage
from pages.review_payment_page import ReviewPaymentPage
from utils.logger import get_logger
from utils.dates import next_trip_dates
from utils.data_provider import get_travellers

log = get_logger()

@given('MakeMyTrip app is launched')
def step_app(context):
    context.home = HomePage(context.driver)
    assert context.driver is not None

@when('user opens flight search')
def step_open(context):
    assert context.home.is_loaded(), 'Flight search not loaded'

@when('user selects dynamic departure and return dates')
def step_dynamic_dates(context):
    dep, ret = next_trip_dates()
    context.departure = dep
    context.return_date = ret
    log.info('DYNAMIC DATES: departure=%s return=%s', dep.isoformat(), ret.isoformat())
    context.home.open_departure_calendar(); context.home.select_date(dep.day, dep.month, dep.year)
    context.home.open_return_calendar(); context.home.select_date(ret.day, ret.month, ret.year); context.home.tap_done()

@when('user selects departure date "{dd}" "{dm}" "{dy}" and return date "{rd}" "{rm}" "{ry}"')
def step_dates(context, dd, dm, dy, rd, rm, ry):
    context.departure = HomePage._as_date(dd, dm, dy)
    context.return_date = HomePage._as_date(rd, rm, ry)
    context.home.open_departure_calendar(); context.home.select_date(dd, dm, dy)
    context.home.open_return_calendar(); context.home.select_date(rd, rm, ry); context.home.tap_done()

@when('user sets travellers to 2 adults 3 children 1 infant and Premium Economy')
def step_travellers(context):
    context.home.open_travellers(); TravellersPage(context.driver).set_travellers(2,3,1)

@when('user searches flights')
def step_search(context):
    context.results = ResultsPage(context.driver)
    for attempt in range(1, 5):
        context.home.search_flights()
        if context.results.has_results():
            log.info('FLIGHTS FOUND on attempt %d', attempt)
            return
        log.warning('No flight cards for selected dates (attempt %d); changing dates', attempt)
        _change_dates(context, attempt)
    raise AssertionError('No flights available for any selected date after 4 attempts')

def _change_dates(context, attempt=1):
    try:
        context.results.return_to_search_form()
    except Exception as e:
        log.warning('Return-to-search failed (attempt %d): %s; retrying in-app', attempt, e)
        context.results.dismiss_popups()
        context.results.recover_error_state()
        context.results.return_to_search_form()
    context.home = HomePage(context.driver)
    assert context.home.is_loaded(), 'Flight search not loaded while changing dates'
    dep, ret = next_trip_dates()
    context.departure = dep
    context.return_date = ret
    log.info('RETRY DATES: departure=%s return=%s', dep.isoformat(), ret.isoformat())
    context.home.open_departure_calendar(); context.home.select_date(dep.day, dep.month, dep.year)
    context.home.open_return_calendar(); context.home.select_date(ret.day, ret.month, ret.year); context.home.tap_done()

@then('flight results should be displayed')
def step_results(context):
    context.results = ResultsPage(context.driver)
    assert context.results.has_results(), 'No flight results displayed'

@when('user opens view experience and returns to results and books flight')
def step_experience_book(context):
    context.results.explore_results()
    context.results.open_view_experience()
    context.results.tour_view_experience()
    context.results.close_view_experience()
    context.results.book_first()

@when('user verifies flight details toggle and selects Premium Flex for onward and return')
def step_flight_details(context):
    context.booking = BookingPage(context.driver)
    context.booking.verify_flight_details_toggle()
    context.booking.select_premium_flex_onward_return()

@when('user continues to trip details and verifies policies and fare breakup')
def step_policy(context):
    context.booking.continue_next()
    context.booking.verify_policy_and_fare()

@when('user fills traveller details and contact')
def step_fill_travellers(context):
    context.booking.continue_next()
    data = get_travellers(getattr(context, 'departure', None))
    log.info('TRAVELLER DATA: from %s', data['source'])
    td = TravellerDetailsPage(context.driver)
    td.wait_loaded()
    adults, children, infants = data['adults'], data['children'], data['infants']
    td.confirm_existing_section('adult', len(adults), people=adults)
    for person in adults:
        td.add_adult(person['first'], person['last'], person['gender'], total=len(adults))
        log.info('ADDED/CONFIRMED ADULT: %s %s (%s)', person['first'], person['last'], person['gender'])
    if adults:
        td.verify_section('adult', len(adults), f"{adults[0]['first']} {adults[0]['last']}")
    td.confirm_existing_section('child', len(children), people=children)
    for person in children:
        td.add_child(person['first'], person['last'], person['gender'], total=len(children))
        log.info('ADDED/CONFIRMED CHILD: %s %s (%s)', person['first'], person['last'], person['gender'])
    if children:
        td.verify_section('child', len(children), f"{children[0]['first']} {children[0]['last']}")
    infant_dob = infants[0]['dob'] if infants else None
    td.confirm_existing_section('infant', len(infants), dob=infant_dob, people=infants)
    for infant in infants:
        td.add_infant(infant['first'], infant['last'], infant['dob'], infant['gender'], total=len(infants))
        log.info('ADDED/CONFIRMED INFANT: %s %s dob=%s', infant['first'], infant['last'], infant['dob'].isoformat())
    if infants:
        td.verify_section('infant', len(infants), f"{infants[0]['first']} {infants[0]['last']}")
    for extra in data.get('extra_infants') or []:
        td.try_add_extra_infant(extra['first'], extra['last'])
    td.add_contact(data['email'])
    log.info('ADDED CONTACT: %s', data['email'])
    context.traveller = td

@when('user continues through payment flow until proceed to pay')
def step_to_pay(context):
    context.traveller.continue_next()
    context.review = ReviewPaymentPage(context.driver)
    assert context.review.continue_until_proceed_to_pay(), 'Proceed to pay not found'

@when('user proceeds to pay and confirms review details')
def step_confirm(context):
    assert context.review.proceed_to_pay(), 'Payment page not reached'

@then('next page after confirm and continue should be captured')
def step_capture(context):
    out = Path(__file__).resolve().parents[1] / 'reports' / 'screenshots'
    out.mkdir(parents=True, exist_ok=True)
    path = out / 'post_confirm_continue.png'
    context.driver.save_screenshot(str(path))
    log.info('Captured: %s', path)
    try:
        context.review.dump_payment_details()
    except Exception as e:
        log.warning('Payment details not captured: %s', e)
    assert path.exists(), f'Capture missing: {path}'
    if not getattr(context.review, 'sold_out', False):
        assert context.review._payment_page_visible(), 'Payment page not reached'
