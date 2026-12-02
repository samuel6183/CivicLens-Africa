import unittest
from backend.economic_snapshot import normalize

class EconomicSnapshotTests(unittest.TestCase):
    def test_missing_and_foreign_rows(self):
        code = "GC.DOD.TOTL.GD.ZS"
        def row(year, value, country="KEN"):
            return {"date":year,"value":value,"countryiso3code":country,"indicator":{"id":code}}
        self.assertEqual(normalize([{},[row("2021",None),row("2020",50),row("2022",70,"UGA")]],code),[{"year":2020,"value":50}])
    def test_duplicate_year(self):
        code = "GC.DOD.TOTL.GD.ZS"
        row = {"date":"2020","value":50,"countryiso3code":"KEN","indicator":{"id":code}}
        with self.assertRaises(ValueError):
            normalize([{},[row,row]],code)
