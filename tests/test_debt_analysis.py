import unittest
import numpy as np
from backend.debt_analysis import debt_step,align,analyse,evaluate,KEYS
class DebtTests(unittest.TestCase):
    def test_identity(self):
        self.assertAlmostEqual(debt_step(60,.10,3,1,2),60/1.1+4)
    def test_alignment(self):
        data={k:{"rows":[{"year":2000,"value":100 if k=="IMF.NGDP" else 50},{"year":2001,"value":110 if k=="IMF.NGDP" else 55}]} for k in KEYS}
        row=align(data)[0]
        self.assertAlmostEqual(debt_step(row["lag_debt"],row["nominal_growth"],row["interest_share"],row["primary_balance"],row["residual"]),row["debt"])
    def test_missing(self):
        self.assertEqual(analyse({})["status"],"insufficient_data")
    def test_origin(self):
        rows=[{"year":2000+i,"debt":i} for i in range(25)]
        e=evaluate(rows,"naive",3,[20,21])
        self.assertEqual(e[0]["origin_year"],2017)
        self.assertEqual(e[0]["forecast"],17)
