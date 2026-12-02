import unittest
import numpy as np
from backend.forecast_analysis import predict, analyse
class ForecastTests(unittest.TestCase):
    def test_naive(self):
        np.testing.assert_allclose(predict([1,2,3],"naive",3),[3,3,3])
    def test_drift(self):
        np.testing.assert_allclose(predict([1,2,3],"drift",3),[4,5,6])
    def test_short(self):
        self.assertEqual(analyse({"rows":[{"year":2000,"value":1}]})["status"],"insufficient_data")
    def test_gap(self):
        rows=[{"year":2000+i,"value":i} for i in range(25) if i!=20]
        self.assertEqual(analyse({"rows":rows})["observations"],4)
