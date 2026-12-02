"""Build a traceable public PDF index and SQLite page store."""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx
from pypdf import PdfReader
from io import BytesIO

ALLOWED = {"treasury.go.ke", "www.treasury.go.ke", "knbs.or.ke", "www.knbs.or.ke", "cob.go.ke", "www.cob.go.ke"}
MAX_BYTES = 25 * 1024 * 1024

def allowed(url):
    p = urlparse(url)
    return p.scheme == "https" and p.hostname in ALLOWED and not p.username and not p.password

def download(client, url):
    for _ in range(5):
        if not allowed(url):
            raise ValueError("Unapproved source")
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.is_redirect:
                url = str(response.url.join(response.headers["location"]))
                continue
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise ValueError("PDF exceeds size limit")
            if not data.startswith(b"%PDF-"):
                raise ValueError("Source did not return PDF")
            return bytes(data), url
    raise ValueError("Too many redirects")

def extract(data):
    reader = PdfReader(BytesIO(data))
    if len(reader.pages) > 300:
        raise ValueError("PDF exceeds page limit")
    return [{"page": i, "text": " ".join((p.extract_text() or "").split())} for i, p in enumerate(reader.pages, 1)]

def build(catalogue, output):
    output.mkdir(parents=True, exist_ok=True)
    records = json.loads(catalogue.read_text(encoding="utf-8"))
    db = sqlite3.connect(output / "documents.sqlite")
    db.executescript("DROP TABLE IF EXISTS pages; CREATE TABLE pages (url TEXT, page INTEGER, text TEXT, sha256 TEXT, PRIMARY KEY(url,page));")
    result = []
    with httpx.Client(timeout=25, headers={"User-Agent":"CivicLens research index/1.0"}) as client:
        for row in records:
            item = dict(row, checked_at=datetime.now(timezone.utc).isoformat(), pages=[])
            if not urlparse(row["url"]).path.lower().endswith(".pdf"):
                item["ingestion_status"] = "metadata_only"
            else:
                try:
                    data, final = download(client, row["url"])
                    pages = extract(data)
                    digest = hashlib.sha256(data).hexdigest()
                    item.update(source_url=final, sha256=digest, page_count=len(pages),
                                ingestion_status="indexed" if any(p["text"] for p in pages) else "no_extractable_text")
                    item["pages"] = [{"page":p["page"],"text":p["text"]} for p in pages if p["text"]]
                    db.executemany("INSERT INTO pages VALUES (?,?,?,?)", [(row["url"],p["page"],p["text"],digest) for p in pages])
                except Exception as exc:
                    item.update(ingestion_status="unavailable", error=type(exc).__name__)
            result.append(item)
    db.commit()
    db.close()
    (output / "document-index.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({s:sum(r["ingestion_status"]==s for r in result) for s in sorted({r["ingestion_status"] for r in result})}))

if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
