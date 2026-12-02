import unittest
from backend.release_gate import assess,MINIMUM,IMF
class ReleaseGateTests(unittest.TestCase):
    def fixture(self):
        return {k:{"status":"available","rows":[{"year":y} for y in range(1980,2025)],"all_rows":[{"year":y} for y in range(1980,2032)],"batch_sha256":"same"} for k in MINIMUM}
    def test_complete(self):
        self.assertEqual(assess(self.fixture(),2026),[])
    def test_missing(self):
        data=self.fixture();data["IMF.NGDP"]["rows"]=[]
        self.assertTrue(assess(data,2026))
    def test_mixed(self):
        data=self.fixture();data["IMF.NGDP"]["batch_sha256"]="different"
        self.assertTrue(assess(data,2026))
