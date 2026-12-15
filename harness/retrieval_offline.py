"""Would plain-language lines on the schema-derived API pages help a search find them? No model, no server, no GPU.

python3 harness/retrieval_offline.py <corpus folder (unpacked)> <schema.yml> [<runs folder with docs-calls.jsonl files>]

Ranks the chunks of the authentik component with a plain keyword (BM25) score, once with the API pages as they are in
the library and once with `corpus_api.py --describe` pages, for the same queries as retrieval_task09.py. The library
itself ranks by embeddings, so this shows the direction a change pushes, not the size of the effect: the live
measure needs the changed pages ingested in a scratch index, which needs the embedder (see the evaluation notes).
"""
import glob
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "harness"))
import apidocs  # noqa: E402
import corpus_api  # noqa: E402
from retrieval_task09 import NEEDS  # noqa: E402


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("_", " "))


def chunks(text: str, name: str) -> list[tuple[str, str]]:
    """(heading, text): one chunk per section of a page; long sections are cut at about 1,500 characters."""
    out, heading, body = [], name, []
    def close():
        joined = "\n".join(body).strip()
        for start in range(0, max(len(joined), 1), 1500):
            if joined[start:start + 1500].strip():
                out.append((heading, joined[start:start + 1500]))
    for line in text.splitlines():
        if line.startswith("#"):
            close()
            heading, body = line.lstrip("# ").strip(), []
        body.append(line)
    close()
    return out


def index(corpus: Path, api_pages: dict[str, str]):
    docs = []
    for path in sorted((corpus / "vendor/authentik").rglob("*.md")):
        if "api-reference" in path.parts:
            continue
        docs += [(str(path.relative_to(corpus)),) + c for c in chunks(path.read_text(errors="replace"), path.name)]
    for name, text in api_pages.items():
        docs += [(f"vendor/authentik/api-reference/{name}",) + c for c in chunks(text, name)]
    bags = [Counter(words(f"{h} {t}")) for _, h, t in docs]
    df = Counter(w for bag in bags for w in bag)
    return docs, bags, df, sum(sum(b.values()) for b in bags) / len(bags)


def rank(query: str, built, top: int = 8) -> list[int]:
    docs, bags, df, mean = built
    n, scores = len(docs), []
    for number, bag in enumerate(bags):
        length, score = sum(bag.values()), 0.0
        for w in set(words(query)):
            if w in bag:
                score += math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5)) * bag[w] * 2.5 / (bag[w] + 1.5 * (0.25 + 0.75 * length / mean))
        scores.append((score, number))
    return [number for score, number in sorted(scores, reverse=True)[:top] if score > 0]


def main() -> int:
    corpus, schema_file = Path(sys.argv[1]), Path(sys.argv[2])
    schema = apidocs.load(schema_file)
    variants = {"as in the library": corpus_api.pages(schema, "authentik", "2026.8.5"),
                "with plain-language lines": corpus_api.pages(schema, "authentik", "2026.8.5", describe=True)}
    result = {}
    for label, pages in variants.items():
        built = index(corpus, pages)
        found = {}
        for need, component, query, marker in NEEDS:
            if component != "authentik":
                continue
            hits = rank(query, built)
            found[need] = next((n for n, h in enumerate(hits, 1) if re.search(marker, f"{built[0][h][1]}\n{built[0][h][2]}")), 0)
        result[label] = found
        if len(sys.argv) > 3:                     # recorded builder queries: how many of the top 3 are API pages
            share = []
            for log in glob.glob(f"{sys.argv[3]}/results-*/drafts/*/task-09-r*/docs-calls.jsonl"):
                for line in open(log):
                    row = json.loads(line)
                    query = row["arguments"].get("query") if row.get("tool") == "search_vendor_docs" else None
                    if query and re.search(r"(?i)\bapi\b|endpoint|/api/", query):
                        top = rank(query, built, 3)
                        share.append(sum("api-reference" in built[0][h][0] for h in top) / max(len(top), 1))
            result[label]["_api_page_share_in_top3_of_api_queries"] = round(sum(share) / max(len(share), 1), 3)
            result[label]["_api_queries"] = len(share)
    names = list(variants)
    print(f"{'need (authentik)':28} {names[0]:>20} {names[1]:>26}")
    for need in result[names[0]]:
        a, b = result[names[0]][need], result[names[1]][need]
        print(f"{need:28} {a if not need.startswith('_') else a:>20} {b:>26}")
    for label in names:
        ranks = [v for k, v in result[label].items() if not k.startswith("_")]
        print(f"found: {label}: {sum(bool(r) for r in ranks)} of {len(ranks)}; at rank 1: {sum(r == 1 for r in ranks)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
