"""Do the prepared additions contain what each level needs? Keyword ranking over the additions only (BM25): it shows that the page
exists and would be found among its own kind, not how the live embedding search will rank it among 100,000 chunks. The live measure is
`ladder/doc_coverage.py` after the operator approves loading the additions.

python3 ladder/doc_additions_check.py <rag-additions folder> <results.json>
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ladder.doc_coverage import NEEDS  # noqa: E402

TOK = re.compile(r"[a-z0-9_]+")


def chunks(root: Path):
    for f in sorted(root.rglob("*.md")):
        parts = re.split(r"(?m)^(?=#{1,3} )", f.read_text())
        for p in parts:
            if p.strip():
                yield str(f.relative_to(root)), p


def main() -> int:
    root = Path(sys.argv[1])
    docs = list(chunks(root))
    toks = [Counter(TOK.findall(t.lower())) for _, t in docs]
    df = Counter(w for c in toks for w in c)
    avg = sum(sum(c.values()) for c in toks) / len(toks)
    def score(q, i):
        s, c, n = 0.0, toks[i], sum(toks[i].values())
        for w in set(TOK.findall(q.lower())):
            if w in c:
                idf = math.log(1 + (len(docs) - df[w] + .5) / (df[w] + .5))
                s += idf * c[w] * 2.2 / (c[w] + 1.2 * (.25 + .75 * n / avg))
        return s
    rows = []
    for level, need, component, query, marker in NEEDS:
        ranked = sorted(range(len(docs)), key=lambda i: -score(query, i))[:8]
        rank = next((n for n, i in enumerate(ranked, 1) if re.search(marker, docs[i][1])), 0)
        present = any(re.search(marker, t) for _, t in docs)
        rows.append({"level": level, "need": need, "present_in_additions": present, "rank_among_additions": rank, "file": docs[ranked[0]][0]})
        print(f"level {level} {need:36} present: {'yes' if present else 'NO '}  rank {rank or '-'}  {docs[ranked[0]][0].split('/')[-1][:50]}")
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
