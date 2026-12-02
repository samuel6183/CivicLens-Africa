import unittest
from backend.imf_weo import parse_csv
HEADER="COUNTRY,INDICATOR,FREQUENCY,TIME_PERIOD,OBS_VALUE,UNIT_MULT,LATEST_ACTUAL_ANNUAL_DATA\n"
class WEOTests(unittest.TestCase):
    def test_filter_and_cutoff(self):
        data=HEADER+"KEN,NGDP,A,2023,100,9,2023\nKEN,NGDP,A,2024,110,9,2023\nUSA,NGDP,A,2023,100,9,2023\nKEN,NGDPD,A,2023,99,9,2023\n"
        self.assertEqual(parse_csv(data.encode())["NGDP"]["rows"],[{"year":2023,"value":100.}])
    def test_duplicate(self):
        line="KEN,NGDP,A,2023,100,9,2023\n"
        with self.assertRaises(ValueError):parse_csv((HEADER+line+line).encode())
    def test_scale_change(self):
        with self.assertRaises(ValueError):parse_csv((HEADER+"KEN,NGDP,A,2022,1,6,2023\nKEN,NGDP,A,2023,100,9,2023\n").encode())
    def test_invalid_response(self):
        with self.assertRaises(ValueError):parse_csv(b"<html>error</html>")

    def test_extended_and_future_separation(self):
        data=HEADER+"KEN,NGDP,A,1980,10,9,2025\nKEN,NGDP,A,2025,100,9,2025\nKEN,NGDP,A,2026,110,9,2025\nKEN,NGDP,A,2031,150,9,2025\n"
        s=parse_csv(data.encode(),current_year=2026)["NGDP"]
        self.assertEqual([r["year"] for r in s["rows"]],[1980,2025])
        self.assertEqual(s["all_rows"][-1]["classification"],"projection")
    def test_unknown_actual_cutoff(self):
        data=HEADER+"KEN,NGDP,A,2024,100,9,\nKEN,NGDP,A,2025,110,9,\n"
        s=parse_csv(data.encode(),current_year=2026)["NGDP"]
        self.assertEqual([r["year"] for r in s["rows"]],[2024])
        self.assertEqual(s["all_rows"][-1]["classification"],"estimate_or_unverified")
