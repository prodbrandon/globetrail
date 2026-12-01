import unittest
from datetime import datetime

from travel_params import (
    extract_budget,
    filter_flights,
    filter_hotels,
    finalize_search_params,
    stated_dates,
)


TODAY = datetime(2026, 11, 30)


class StatedDatesTest(unittest.TestCase):
    def test_named_day_is_kept(self):
        outbound, _returning = stated_dates(
            "flights from Phoenix to Tokyo under $900 leaving December 18",
            TODAY,
        )
        self.assertEqual(outbound, "2026-12-18")

    def test_next_weekday_and_relative_week(self):
        friday, _ = stated_dates("next Friday", TODAY)
        two_weeks, _ = stated_dates("in two weeks", TODAY)
        self.assertEqual(friday, "2026-12-04")
        self.assertEqual(two_weeks, "2026-12-14")

    def test_month_only_and_no_date_stay_empty(self):
        self.assertEqual(stated_dates("in December", TODAY), (None, None))
        self.assertEqual(stated_dates("from NYC to Paris", TODAY), (None, None))

    def test_explicit_year_wins_over_the_month_day_match(self):
        outbound, _ = stated_dates("December 18, 2027", TODAY)
        self.assertEqual(outbound, "2027-12-18")


class FinalizeTest(unittest.TestCase):
    def test_exit_sentence_keeps_date_budget_and_airports(self):
        params = finalize_search_params(
            "flights from Phoenix to Tokyo under $900 leaving December 18",
            {"outbound_date": "2026-12-30", "departure_id": "XXX", "arrival_id": "YYY", "type": "1"},
            today=TODAY,
        )
        self.assertEqual(params["outbound_date"], "2026-12-18")
        self.assertEqual(params["max_price"], 900)
        self.assertEqual(params["departure_id"], "PHX")
        self.assertEqual(params["arrival_id"], "NRT")
        self.assertEqual(params["destination_city"], "Tokyo")

    def test_missing_date_is_not_replaced(self):
        params = finalize_search_params(
            "flights from Phoenix to Tokyo",
            {"outbound_date": "2026-12-30"},
            today=TODAY,
        )
        self.assertIsNone(params["outbound_date"])

    def test_parenthetical_airport_codes_win(self):
        params = finalize_search_params(
            "Round trip flights from Tokyo (HND) to Paris (ORY)",
            {},
            trip_type="round_trip",
            today=TODAY,
        )
        self.assertEqual(params["departure_id"], "HND")
        self.assertEqual(params["arrival_id"], "ORY")
        self.assertEqual(params["destination_city"], "Paris")

    def test_globe_iata_overrides_the_model(self):
        params = finalize_search_params(
            "Round trip flights from Phoenix to Tokyo",
            {},
            locations=[
                {"name": "Phoenix", "iata": "PHX"},
                {"name": "Tokyo", "iata": "HND"},
            ],
            trip_type="round_trip",
            today=TODAY,
        )
        self.assertEqual(params["arrival_id"], "HND")
        self.assertEqual(params["type"], "1")
        self.assertIsNone(params["outbound_date"])

    def test_one_way_clears_the_return(self):
        params = finalize_search_params(
            "one way from Boston to London leaving January 15th",
            {},
            trip_type="one_way",
            today=TODAY,
        )
        self.assertEqual(params["outbound_date"], "2027-01-15")
        self.assertIsNone(params["return_date"])
        self.assertEqual(params["departure_id"], "BOS")
        self.assertEqual(params["arrival_id"], "LHR")


class BudgetFilterTest(unittest.TestCase):
    def test_flights_and_hotels_over_the_ceiling_are_removed(self):
        flights, omitted = filter_flights(
            [{"price": 800}, {"price": 900}, {"price": 1200}, {"price": 0}],
            900,
        )
        self.assertEqual([flight["price"] for flight in flights], [800, 900, 0])
        self.assertEqual(omitted, 1)

        hotels, omitted_hotels = filter_hotels(
            [
                {"rate_per_night": {"extracted_lowest": 180}},
                {"rate_per_night": {"lowest": "$950"}},
            ],
            extract_budget("hotels under $400"),
        )
        self.assertEqual(len(hotels), 1)
        self.assertEqual(omitted_hotels, 1)


if __name__ == "__main__":
    unittest.main()
