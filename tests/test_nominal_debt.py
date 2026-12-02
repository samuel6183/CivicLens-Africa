import unittest
from backend.nominal_debt import attach_amounts
class NominalDebtTests(unittest.TestCase):
    def data(self,gdp):
        return {"IMF.GGXWDG_NGDP":{"batch_sha256":"same","scales_reported":["0"],"rows":[],"all_rows":[{"year":2025,"value":70,"classification":"estimate_or_unverified"}]},"IMF.NGDP":{"batch_sha256":"same","scales_reported":["9"],"all_rows":[{"year":2025,"value":gdp}]},"NY.GDP.MKTP.CN":{"rows":[{"year":2025,"value":17e12}]}}
    def test_expanded(self):
        d=self.data(17e12);attach_amounts(d,2026);self.assertAlmostEqual(d["IMF.GGXWDG_NGDP"]["all_rows"][0]["debt_kes"],11.9e12)
    def test_billions(self):
        d=self.data(17000);attach_amounts(d,2026);self.assertAlmostEqual(d["IMF.GGXWDG_NGDP"]["all_rows"][0]["debt_kes"],11.9e12)
    def test_no_reference(self):
        d=self.data(17e12);del d["NY.GDP.MKTP.CN"];attach_amounts(d,2026);self.assertNotIn("debt_kes",d["IMF.GGXWDG_NGDP"]["all_rows"][0])
