#!/usr/bin/env python3
"""Fill the local-collection parts of real-data.json from the contributor's own raw pages. Standard library only.

The contributor keeps their raw pages and one parsed file on their machine. The parsed file is JSON Lines, one
line per record as read from the real pages, before anonymisation:

    {"kind": "venues", "source_id": "ot-la", "collected_at": "2026-12-08", "page": "la/listing-0412.html",
     "date": null, "fields": {"name": "...", "cuisine": "Californian", "phone": "...", "url": "..."}}

`page` is the raw file's path under --raw; `date` is the record's own date when it has one (a sitting, an
observation), otherwise the collection month counts. This script writes, per record kind in the manifest:
local_collection (records by source and by month, pages, raw files, bytes, a SHA-256 over the sorted file list
with sizes, collection dates), local_distributions for the kinds that need them, and leak_scan: every value of a
kind's `identifying_fields` (the real names, phones, URLs and IDs) searched for in the seed files.

    python3 collect_stats.py --app apps/<app> --raw ~/raw/<app> --parsed ~/raw/<app>/parsed.jsonl [--write]
"""
import argparse, hashlib, json, os, re, sys
from collections import Counter, defaultdict
from datetime import date
from data_dates import counting_zone, month


def dig(obj, path):
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return None
        obj = obj[part]
    return obj


def values(obj):
    if isinstance(obj, str) or type(obj) is int:
        yield str(obj).strip().lower()
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from values(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from values(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True)
    ap.add_argument("--manifest", default="evidence/data/real-data.json")
    ap.add_argument("--raw", required=True, help="folder holding the saved pages (stays on your machine)")
    ap.add_argument("--parsed", required=True, help="JSON Lines of the records as read, before anonymisation")
    ap.add_argument("--min-term", type=int, default=4,
                    help="minimum length for substring matching; shorter values use token or field matching")
    ap.add_argument("--write", action="store_true", help="write the results into the manifest")
    a = ap.parse_args()

    mpath = os.path.join(a.app, a.manifest)
    man = json.load(open(mpath, encoding="utf-8"))
    try:
        zone = counting_zone(man.get("timezone"))
    except ValueError as exc:
        ap.error(str(exc))
    kinds = {k["kind"]: k for k in man["kinds"]}
    recs = defaultdict(list)
    for line in open(a.parsed, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            recs[r["kind"]].append(r)

    seeds = [json.load(open(os.path.join(a.app, f), encoding="utf-8")) for f in man["seed_files"]]
    seed_count = {}
    for name, k in kinds.items():
        seed_count[name] = sum(len(dig(s, k["path"]) or []) for s in seeds)

    local, dists, terms = [], {}, defaultdict(set)
    incomplete = False
    for name, rows in recs.items():
        k = kinds.get(name)
        if not k:
            print(f"warning: kind {name} is not in the manifest; skipped", file=sys.stderr)
            continue
        pages = sorted({r["page"] for r in rows if isinstance(r.get("page"), str) and r["page"].strip()})
        unnamed = sum(not isinstance(r.get("page"), str) or not r["page"].strip() for r in rows)
        sizes = []
        missing = 0
        for p in pages:
            f = os.path.join(a.raw, p)
            if os.path.isfile(f):
                sizes.append((p, os.path.getsize(f)))
            else:
                missing += 1
        if missing or unnamed:
            incomplete = True
            print(f"error: {name}: {missing} raw pages missing or not files; {unnamed} records lack a page path; "
                  "manifest will not be written", file=sys.stderr)
        listing = "".join(f"{p}\t{s}\n" for p, s in sizes).encode()
        by_month = Counter(month(r.get("date") or r.get("collected_at"), zone) for r in rows)
        local.append({
            "kind": name, "records": len(rows), "pages": len(sizes), "raw_files": len(sizes),
            "raw_bytes": sum(s for _, s in sizes if s > 0),
            "raw_list_sha256": hashlib.sha256(listing).hexdigest(),
            "by_source": dict(Counter(r.get("source_id", "?") for r in rows)),
            "by_month": dict(sorted((m, c) for m, c in by_month.items() if m)),
            "dates": sorted({(r.get("collected_at") or "")[:10] for r in rows if r.get("collected_at")}),
        })
        # Distributions only where the seed holds under a tenth of what was collected.
        if seed_count.get(name, 0) < 0.1 * len(rows):
            for f in k.get("distribution_fields", []):
                dists.setdefault(name, {})[f] = dict(Counter(str((r.get("fields") or {}).get(f)) for r in rows))
        for f in k.get("identifying_fields", []):
            for r in rows:
                for s in values(dig(r.get("fields") or {}, f)):
                    if s:
                        terms[s].add((name, f))

    hits = []
    text = [s for seed in seeds for s in values(seed)]
    for t in sorted(terms):
        numeric = t.lstrip("-").isdigit()
        if numeric and len(t.lstrip("-")) < a.min_term:
            # A short ID such as 12 must not match a price or a seat count of 12.
            # Compare it in its declared kind/field, including JSON string/int variants.
            found = any(t in values(dig(row, field))
                        for name, field in terms[t] for seed in seeds
                        for row in (dig(seed, kinds[name]["path"]) or []))
        elif numeric or len(t) < a.min_term:
            token = re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)")
            found = any(token.search(s) for s in text)
        else:
            found = any(t in s for s in text)
        if found:
            hits.append(t)
    scan = {"run_at": date.today().isoformat(), "terms": len(terms), "hits": len(hits),
            "covers": sorted({f for k in kinds.values() for f in k.get("identifying_fields", [])})}

    summary = ", ".join(f"{x['kind']} {x['records']:,} records / {x['raw_files']:,} raw files" for x in local)
    print("local collection: " + summary)
    print(f"distributions written for: {', '.join(dists) or 'none needed'}")
    print(f"leak scan: {len(terms):,} real values searched, {len(hits)} found in the seed")
    if a.write and not incomplete:
        man["local_collection"] = local
        if dists:
            man["local_distributions"] = dists
        man["leak_scan"] = scan
        json.dump(man, open(mpath, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"written to {mpath}")
    sys.exit(1 if hits or incomplete else 0)


if __name__ == "__main__":
    main()
