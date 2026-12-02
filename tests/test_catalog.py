import json
import unittest
import tempfile
import os
from unittest.mock import patch
from pathlib import Path
from backend.ingest import import_documents
from backend.store import search

class CatalogTests(unittest.TestCase):
    def test_catalog(self):
        path=Path("frontend/documents.json")
        rows=json.loads(path.read_text())
        self.assertGreaterEqual(len(rows),6)
        self.assertEqual(len({(r["country"],r["url"]) for r in rows}),len(rows))
        for row in rows:
            for key in ("country","category","title","publisher","url","summary"):
                self.assertTrue(row.get(key), key)
            self.assertTrue(row["url"].startswith("https://"))
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ,{"CIVICLENS_DB":tmp+"/test.sqlite3"}):
                self.assertEqual(import_documents(path),len(rows))
                import_documents(path)
                self.assertEqual(search()["total"],len(rows))
                expected=sum(all(w in " ".join(r[k] for k in ("title","summary","publisher")).lower() for w in ("economic","survey")) for r in rows)
                self.assertGreaterEqual(expected,2)
                self.assertEqual(search(q="economic survey")["total"],expected)
