#!/usr/bin/env python3
"""The library's Ansible module pages with their full return values, for the arms that read corrected pages (docs/ladder/phase-e-plan-2026-12-28.md).

    python3 ladder/page_corrections.py RAW PAGES OUT.json

RAW is ansible-doc's own output (ansible-doc-guest.json), PAGES the folder that was loaded into the library as corpus 2. For each page whose return values
change, OUT holds the page's path, the sha256 of the page as loaded, and its "Return values" part before and after. harness/docsproxy.py applies it; the
library itself is not changed. Every returned field is read back from the new text and compared with RAW by a parser that shares no code with the writer, and
nothing outside the "Return values" part may differ. OUT is not written if a check fails, and an existing OUT is not replaced.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ladder.docs_prep import module_page  # noqa: E402

HEAD = "\n## Return values\n\n"
FIELD = re.compile(r"^((?:  )*)- `([^`]+)` \(([^;)]*)(?:; returned (.*?))?\): ", re.M)


def split(page: str) -> tuple[str, str]:
    """The page up to and including the heading, and the return values after it. Pages without them give an empty second part."""
    if HEAD not in page:
        return page, ""
    before, after = page.rsplit(HEAD, 1)
    return before + HEAD, after


def expected(fields: dict, prefix: tuple = ()) -> dict:
    """path -> (type, sample) of every returned field in ansible-doc's output, nested ones included."""
    out = {}
    for name, v in fields.items():
        kind = v.get("type", "") + (" of " + v["elements"] if v.get("elements") else "")
        out[(*prefix, name)] = (kind, v["sample"] if "sample" in v else None)
        out.update(expected(v.get("contains") or {}, (*prefix, name)))
    return out


def written(section: str) -> dict:
    """path -> (type, text of the entry), read back from the page."""
    out, path, found = {}, [], list(FIELD.finditer(section))
    for m, following in zip(found, [*found[1:], None]):
        depth = len(m[1]) // 2
        path = [*path[:depth], m[2]]
        out[tuple(path)] = (m[3], section[m.end():following.start() if following else None])
    return out


def same_json(text: str, value) -> bool:
    try:
        return json.loads(text) == value
    except ValueError:
        return False


def problems(fields: dict, section: str) -> list[str]:
    want, have = expected(fields), written(section)
    found = [f"missing {'.'.join(p)}" for p in want if p not in have] + [f"not in the source: {'.'.join(p)}" for p in have if p not in want]
    for path, (kind, sample) in want.items():
        if path not in have:
            continue
        got, text = have[path]
        if got != kind:
            found.append(f"{'.'.join(path)}: type {got!r}, source {kind!r}")
        if sample is not None:
            m = re.search(r"Sample: (?:`` (.*) ``|`(.*?)`)(?: Each item has these fields:| Fields:)?\s*$", text)
            shown = (m[1] or m[2]) if m else None
            if shown is None or not (shown == sample or same_json(shown, sample)):
                found.append(f"{'.'.join(path)}: sample {shown!r}, source {sample!r}")
    return found


def corrections(docs: dict, pages: Path) -> tuple[dict, list[str]]:
    out, bad = {}, []
    for fqcn, doc in sorted(docs.items()):
        file = next(pages.rglob(f"{fqcn}.md"))
        old, new = file.read_text(encoding="utf-8"), module_page(fqcn, doc, "ansible-doc -j on the validation guest")
        if old == new:
            continue
        (before, was), (same, now) = split(old), split(new)
        if before != same:
            bad.append(f"{fqcn}: the page differs outside its return values")
        bad += [f"{fqcn}: {p}" for p in problems(doc.get("return") or {}, now)]
        out[str(file.relative_to(pages))] = {"page_sha256": hashlib.sha256(old.encode()).hexdigest(), "before": was, "after": now}
    return out, bad


def main() -> int:
    raw, pages, out = map(Path, sys.argv[1:4])
    docs = json.loads((raw / "ansible-doc-guest.json").read_text())
    pages_changed, bad = corrections(docs, pages)
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    with out.open("x") as f:
        json.dump(pages_changed, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    print(f"{len(pages_changed)} pages, {sum(len(expected(d.get('return') or {})) for d in docs.values())} fields checked, "
          f"{sum(len(p['after']) - len(p['before']) for p in pages_changed.values())} characters added")
    return 0


if __name__ == "__main__":
    sys.exit(main())
