import unittest
from io import BytesIO
from pypdf import PdfWriter
from backend.public_ingestion import allowed, extract

class PublicIngestionTests(unittest.TestCase):
    def test_sources(self):
        self.assertTrue(allowed("https://www.treasury.go.ke/a.pdf"))
        self.assertFalse(allowed("http://www.treasury.go.ke/a.pdf"))
        self.assertFalse(allowed("https://treasury.go.ke.evil.example/a.pdf"))
    def test_blank_pdf(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100,height=100)
        buf = BytesIO()
        writer.write(buf)
        self.assertEqual(extract(buf.getvalue()), [{"page":1,"text":""}])
