"""Dependency-free TF-IDF retrieval over publication metadata, not document full text."""
import math
import re
from collections import Counter

def tokens(text):
    return re.findall(r"\b\w+\b", text.casefold())

def rank_documents(query, documents, limit=5):
    """Return positive cosine matches with stable ordering and explicit source links."""
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    docs = list(documents)
    counts = [Counter(tokens(" ".join(str(d.get(k,"")) for k in ("title","summary","publisher","category")))) for d in docs]
    df = Counter(t for c in counts for t in c)
    def vector(c):
        return {t: (1+math.log(n))*(1+math.log((len(docs)+1)/(df[t]+1))) for t,n in c.items() if t in df}
    q = vector(Counter(tokens(query)))
    norm = lambda v: math.sqrt(sum(x*x for x in v.values()))
    qn = norm(q)
    if not qn:
        return []
    results = []
    for i,c in enumerate(counts):
        v = vector(c)
        vn = norm(v)
        score = sum(q[t]*v.get(t,0) for t in q)/(qn*vn) if vn else 0
        if score>0:
            results.append((score,i))
    return [{"document":docs[i],"score":round(score,6)} for score,i in sorted(results,key=lambda x:(-x[0],x[1]))[:limit]]
