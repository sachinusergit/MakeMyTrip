Feature: MakeMyTrip Flight Booking

  @mmt @android @ios
  Scenario: Verify flight booking flow end-to-end
    Given MakeMyTrip app is launched
    When user opens flight search
    And user selects dynamic departure and return dates
    And user sets travellers to 2 adults 3 children 1 infant and Premium Economy
    And user searches flights
    Then flight results should be displayed
    When user opens view experience and returns to results and books flight
    And user verifies flight details toggle and selects Premium Flex for onward and return
    And user continues to trip details and verifies policies and fare breakup
    And user fills traveller details and contact
    And user continues through payment flow until proceed to pay
    And user proceeds to pay and confirms review details
    Then next page after confirm and continue should be captured
