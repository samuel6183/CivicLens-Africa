import unittest
from backend.official_debt import parse_cbk,parse_bulletin
class OfficialDebtTests(unittest.TestCase):
    def test_cbk(self):
        html="<h2>Public Debt (Ksh Million)</h2><table><tr><td>2021</td><td>December</td><td>4,032,368.18</td><td>4,174,371.53</td><td>8,206,739.71</td></tr></table>"
        self.assertAlmostEqual(parse_cbk(html,"2026-12-02")[0]["total_kes"],8206739710000)
    def test_treasury(self):
        text="PUBLIC DEBT BULLETIN AUGUST 2026 total public debt stood at Ksh 13,467.52 billion Domestic debt stock amounted to Ksh 7,668.39 billion (41.2 percent of GDP). External debt stock was Ksh 5,799.13 billion (31.1 percent of GDP)."
        r=parse_bulletin(text,"source","2026-12-02")
        self.assertEqual(r["period"],"2026-08");self.assertAlmostEqual(r["total_gdp_pct"],72.3)
    def test_bad_total(self):
        with self.assertRaises(ValueError):parse_cbk("<h2>Public Debt (Ksh Million)</h2><tr><td>2021</td><td>December</td><td>10</td><td>20</td><td>99</td></tr>","now")
