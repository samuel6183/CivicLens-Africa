import unittest
from fastapi.testclient import TestClient
from backend.main import app
from backend.retrieval import rank_documents

class RetrievalTests(unittest.TestCase):
    def test_rank_and_unknown(self):
        docs=[{"title":"Budget policy","url":"https://example.org/budget"},{"title":"Health survey","url":"https://example.org/health"}]
        self.assertEqual(rank_documents("BUDGET",docs)[0]["document"],docs[0])
        self.assertEqual(rank_documents("unmatched",docs),[])
        self.assertEqual(rank_documents("   ",docs),[])
        self.assertEqual(rank_documents("budget",[]),[])
    def test_api(self):
        with TestClient(app) as client:
            response=client.get("/api/retrieval",params={"q":"budget","limit":2})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()["scope"],"publication metadata only")
            self.assertTrue(response.json()["matches"])
            self.assertEqual(client.get("/api/retrieval",params={"q":"budget","limit":51}).status_code,422)
