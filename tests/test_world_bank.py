import unittest,io,zipfile
from datetime import datetime,timezone
from backend.world_bank import parse_zip,retain_previous,source
class WorldBankTests(unittest.TestCase):
    def test_csv(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("API_test.csv",'Data Source,World Development Indicators\n\nCountry Name,Country Code,Indicator Name,Indicator Code,1980,2024\nKenya,KEN,GDP,TEST,1,2\n')
        self.assertEqual(parse_zip(b.getvalue(),"TEST",2026),[{"year":1980,"value":1.},{"year":2024,"value":2.}])
    def test_backup_age(self):
        now=datetime(2026,12,2,tzinfo=timezone.utc)
        old={"source":source("TEST"),"status":"available","rows":[{"year":2024,"value":2}],"retrieved_at":"2026-12-01T00:00:00+00:00"}
        self.assertEqual(retain_previous(old,"TEST",now)["retrieved_at"],old["retrieved_at"])
        old["retrieved_at"]="2026-10-01T00:00:00+00:00"
        self.assertIsNone(retain_previous(old,"TEST",now))
    def test_wrong_source(self):
        self.assertIsNone(retain_previous({"source":"other"},"TEST",datetime.now(timezone.utc)))
