#!/usr/bin/env python3
"""Check an Environment dataset's real data against the env-real-data rules.

Reads <app>/evidence/data/real-data.json (the manifest), the labels file it names, the App's
contribution/dataset.json (sources), and the seed files. Prints the real share by record kind and month, the
local collection beside the seed, distributions, the seed clocks and a built-in leak scan. Evidence errors
exit 1. Review guidance is advisory. Standard library only.

    python3 check_real_data.py --app apps/<app> [--json out.json] [--html report.html]
"""
import argparse, hashlib, json, os, random, re, sys
from collections import Counter, defaultdict
from urllib.parse import urlsplit

from data_dates import counting_zone, month, when

LABELS = ("real", "mixed", "filled", "synthetic")
TEXT_POLICIES = ("rewritten", "licensed", "facts-only")
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?(\d{3})\)?[\s.-]?(\d{3})[\s.-]?(\d{4})(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@([\w-]+\.)+[A-Za-z]{2,}")
URL = re.compile(r"(?:https?://|www\.)[^\s\"'<>)]+", re.I)
SAFE_HOST = re.compile(r"(^|\.)(example(\.com|\.org|\.net)?|test|invalid|localhost)$", re.I)


def dig(obj, path):
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return None
        obj = obj[part]
    return obj


def strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from strings(v, f"{path}[{i}]")


def leak_scan(seeds, product_domains):
    hits = defaultdict(list)
    domains = [d.lower() for d in product_domains]
    for name, seed in seeds:
        for path, s in strings(seed):
            for m in PHONE.finditer(s):
                if not (m.group(2) == "555" and m.group(3).startswith("01")):
                    hits["phone numbers outside 555-01xx"].append(f"{name}:{path}")
            for m in EMAIL.finditer(s):
                if not SAFE_HOST.search(m.group(0).split("@", 1)[1]):
                    hits["email addresses outside example/test domains"].append(f"{name}:{path}")
            for m in URL.finditer(s):
                url = m.group(0)
                try:
                    host = urlsplit("//" + url if url.lower().startswith("www.") else url).hostname
                except ValueError:
                    host = None
                if not host or not SAFE_HOST.search(host.rstrip(".")):
                    hits["links outside example/test hosts"].append(f"{name}:{path}")
            low = s.lower()
            for d in domains:
                if d and d in low:
                    hits[f"mentions of {d}"].append(f"{name}:{path}")
    return hits


def read_rows(kind, seeds, fails):
    """Keep track of which seeds actually contain the kind for freshness checks."""
    rows, present = [], []
    for filename, seed in seeds:
        items = dig(seed, kind["path"])
        if not isinstance(items, list) or any(not isinstance(r, dict) for r in items):
            fails.append(f"{filename}: {kind['path']} must be an array of records")
        elif items:
            present.append(filename)
            rows.extend(items)
    if not rows and kind["public"]:
        fails.append(f"{kind['kind']}: no public records found in any seed")
    return rows, present


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, help="App directory, e.g. apps/<app>")
    ap.add_argument("--manifest", default="evidence/data/real-data.json")
    ap.add_argument("--dataset", default="contribution/dataset.json")
    ap.add_argument("--threshold", type=float, default=0.8, help="flag lower public shares for review")
    ap.add_argument("--min-per-filter", type=int, default=5, help="flag thinner filter values for review")
    ap.add_argument("--clock-days", type=int, default=31, help="freshness advisory for time-sensitive kinds")
    ap.add_argument("--examples", type=int, default=3, help="real records, in all, that need a side-by-side picture")
    ap.add_argument("--json")
    ap.add_argument("--html", help="write a one-page visual report here")
    a = ap.parse_args()
    if not 0 <= a.threshold <= 1 or min(a.min_per_filter, a.clock_days, a.examples) < 0:
        ap.error("threshold must be in [0, 1] and counts and days must be non-negative")

    man = json.load(open(os.path.join(a.app, a.manifest), encoding="utf-8"))
    try:
        zone = counting_zone(man.get("timezone"))
    except ValueError as exc:
        ap.error(str(exc))
    labels_path = os.path.join(a.app, man["labels"])
    labels = json.load(open(labels_path, encoding="utf-8"))
    # The examples are drawn with a seed taken from the labels file, so nobody chooses them.
    label_seed = int(hashlib.sha256(open(labels_path, "rb").read()).hexdigest()[:12], 16)
    fails, notes, table, local_rows, dists, samples = [], [], [], [], [], {}
    kinds_view = []
    pool = []  # (kind, id) of every real or mixed record in a public kind
    low_months = {}
    per_record = defaultdict(list)

    # Sources live in the App's contribution/dataset.json; the manifest only refers to them.
    ds_path = os.path.join(a.app, a.dataset)
    sources = {}
    if os.path.exists(ds_path):
        sources = {s["source_id"]: s for s in json.load(open(ds_path, encoding="utf-8")).get("sources", [])}
    else:
        fails.append(f"no {a.dataset}: the sources must be declared there")
    collected_sources = {i: s for i, s in sources.items() if s.get("kind") in ("collected", "reused")}
    source_dates = {sid: when((s.get("collection") or {}).get("collected_at"), zone)
                    for sid, s in collected_sources.items()}
    dates, clock_checks = set(), []
    seed_files = man.get("seed_files", [])
    kinds = man.get("kinds", [])
    if not isinstance(seed_files, list) or not seed_files:
        fails.append("seed_files must list at least one seed")
        seed_files = []
    if not isinstance(kinds, list) or not kinds:
        fails.append("kinds must list at least one record kind")
        kinds = []
    seeds = []
    for f in seed_files:
        try:
            with open(os.path.join(a.app, f), encoding="utf-8") as fh:
                seeds.append((f, json.load(fh)))
        except (OSError, ValueError) as exc:
            fails.append(f"{f}: cannot read seed ({exc})")
    clocks = man.get("clocks") or {}
    seed_times = {f: when(clocks.get(f), zone) for f in seed_files}
    for f, stamp in seed_times.items():
        if not stamp:
            fails.append(f"{f}: seed clock missing or invalid in the manifest (clocks)")
    local = {x["kind"]: x for x in man.get("local_collection", [])}
    counts = {x["kind"]: x for x in man.get("product_counts", [])}
    rng = random.Random(label_seed)

    for k in kinds:
        name, idf = k["kind"], k.get("id_field", "id")
        rows, present = read_rows(k, seeds, fails)
        lc = local.get(name)
        source_ids = set((lc or {}).get("by_source", {}))
        by_month, total, real_ids = defaultdict(Counter), Counter(), []
        for r in rows:
            rid = r.get(idf)
            if rid is None or rid == "":
                fails.append(f"{name}: missing record ID in {idf}")
                continue
            lab = labels.get(str(rid)) or {}
            lb = lab.get("label")
            if lb not in LABELS:
                per_record[(name, "have no valid label")].append(rid)
                lb = "unlabelled"
            if lb in ("real", "mixed"):
                real_ids.append(rid)
                if not (lab.get("source_id") and lab.get("page_sha256")):
                    per_record[(name, f"{lb} records lack source_id or page_sha256")].append(rid)
                elif lab["source_id"] not in collected_sources:
                    per_record[(name, f"{lb} records name a source that dataset.json does not list as collected")].append(rid)
                else:
                    source_ids.add(lab["source_id"])
                    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(lab["page_sha256"])):
                        per_record[(name, "invalid page_sha256")].append(rid)
                    if not when(lab.get("collected_at"), zone):
                        per_record[(name, "missing or invalid collected_at")].append(rid)
            if lb == "mixed" and not (lab.get("fields") and lab.get("reason")):
                per_record[(name, "mixed records lack the changed fields or the reason")].append(rid)
            if lb == "filled" and not lab.get("based_on"):
                per_record[(name, "filled records lack based_on")].append(rid)
            if lb == "synthetic" and k.get("public") and not lab.get("reason"):
                per_record[(name, "synthetic records in a public kind lack a reason")].append(rid)
            m = month(r.get(k["date_field"]), zone) if k.get("date_field") else "all"
            if m is None:
                per_record[(name, f"missing or invalid {k['date_field']}")].append(rid)
            by_month[m or "undated"][lb] += 1
            total[lb] += 1

        kind_dates = sorted({source_dates[sid] for sid in source_ids if source_dates.get(sid)})
        first_collected = kind_dates[0].strftime("%Y-%m") if kind_dates else None
        kinds_view.append({"name": name, "public": bool(k.get("public")), "reason": k.get("reason"),
                           "first_collected": first_collected,
                           "by_month": {m: dict(c) for m, c in by_month.items()}, "total": dict(total), "count": len(rows)})
        if not k.get("public"):
            if not k.get("reason"):
                fails.append(f"{name}: private kind without a reason")
            table.append((name, "all", total, "private"))
            continue

        dates.update(kind_dates)
        if not kind_dates:
            fails.append(f"{name}: no collection date for its sources in dataset.json")
        else:
            for sid in sorted(source_ids):
                if sid in collected_sources and not source_dates[sid]:
                    fails.append(f"{name}: no collection date for {sid} in dataset.json")
        if k.get("time_sensitive") and kind_dates:
            for f in present:
                stamp = seed_times[f]
                if not stamp:
                    continue
                gap = min(abs(stamp.date() - d.date()).days for d in kind_dates)
                clock_checks.append({"kind": name, "seed": f, "dates": kind_dates, "ok": gap <= a.clock_days})
                if gap > a.clock_days:
                    notes.append(f"{name} in {f}: seed clock is {gap} days from the nearest collection "
                                 f"(advisory limit {a.clock_days} days). Review freshness for this scenario.")
        for m in sorted(by_month):
            c = by_month[m]
            n = sum(c.values()) or 1
            if m in ("all", "undated") or not first_collected or m >= first_collected:
                share, need = (c["real"] + c["mixed"]) / n, "real+mixed"
            else:
                share, need = (c["real"] + c["mixed"] + c["filled"]) / n, "real+mixed+filled"
            ok = share >= a.threshold
            table.append((name, m, c, f"{need} {share:.0%}" + ("" if ok else " REVIEW")))
            if not ok:
                low_months.setdefault(name, []).append(m)

        # Facts may be copied; text and pictures are someone's expression; people are invented.
        if k.get("text_fields") and k.get("text_policy") not in TEXT_POLICIES:
            fails.append(f"{name}: text fields {k['text_fields']} without text_policy ({', '.join(TEXT_POLICIES)})")
        if k.get("people_fields") and k.get("people") != "invented":
            fails.append(f"{name}: people fields {k['people_fields']} not declared invented")
        if k.get("picture_fields") and not (man.get("pictures") or {}).get("licence"):
            fails.append(f"{name}: picture fields without a pictures licence in the manifest")

        if not lc:
            fails.append(f"{name}: no local collection statistics in the manifest")
        else:
            if lc.get("records", 0) < len(real_ids):
                fails.append(f"{name}: seed holds {len(real_ids)} real/mixed records but the local collection reports {lc.get('records')}")
            for key in ("pages", "raw_files", "raw_bytes", "raw_list_sha256", "by_source", "dates"):
                if not lc.get(key):
                    fails.append(f"{name}: local collection lacks {key}")
            if k.get("date_field") and not lc.get("by_month"):
                fails.append(f"{name}: local collection lacks the count by month")
            if lc.get("by_source"):
                if sum(lc["by_source"].values()) != lc.get("records"):
                    fails.append(f"{name}: local by_source sums to {sum(lc['by_source'].values())}, not {lc.get('records')}")
                for sid in lc["by_source"]:
                    if sid not in collected_sources:
                        fails.append(f"{name}: local source {sid} is not a collected source in dataset.json")
            local_rows.append((name, lc, len(rows)))

        # The seed's distributions beside the local collection's, so a skewed pick shows.
        for f in k.get("distribution_fields", []):
            seed_d = Counter(str(r.get(f)) for r in rows)
            loc_d = ((man.get("local_distributions") or {}).get(name) or {}).get(f)
            needed = bool(lc and lc.get("records") and len(rows) < 0.1 * lc["records"])
            if not loc_d:
                if needed:
                    fails.append(f"{name}: the seed holds under a tenth of the local collection, so it needs the local distribution of {f}")
                continue
            ls, ss = sum(loc_d.values()) or 1, sum(seed_d.values()) or 1
            keys = set(loc_d) | set(seed_d)
            tvd = 0.5 * sum(abs(loc_d.get(v, 0) / ls - seed_d.get(v, 0) / ss) for v in keys)
            dists.append((name, f, loc_d, seed_d, tvd))
            if tvd > 0.3:
                notes.append(f"{name}.{f}: the seed's distribution is {tvd:.0%} away from the local collection; the selection rule should say why")

        if k.get("catalogue"):
            if name not in counts:
                fails.append(f"{name}: catalogue without the product's own count")
            else:
                notes.append(f"{name}: {len(rows)} in the seed against {counts[name]['count']} on the product ({counts[name]['query']})")
            for f in k.get("filters", []):
                per = Counter(str(r[f]) for r in rows if r.get(f) not in (None, ""))
                if sum(per.values()) != len(rows):
                    fails.append(f"{name}: records missing declared filter field {f}")
                thin = {v: c for v, c in per.items() if c < a.min_per_filter}
                if thin:
                    notes.append(f"{name}: filter {f} has values with fewer than {a.min_per_filter} records: {thin}")

        pool.extend((name, rid) for rid in real_ids)

    # Three examples in all, drawn with a seed taken from the labels file, so nobody chooses them.
    if a.examples and pool:
        ex_dir = os.path.join(a.app, "evidence/data/examples")
        for name, rid in rng.sample(sorted(pool, key=lambda x: (x[0], str(x[1]))), min(a.examples, len(pool))):
            samples.setdefault(name, []).append(rid)
            if not any(os.path.exists(os.path.join(ex_dir, f"{rid}{ext}")) for ext in (".png", ".jpg", ".jpeg")):
                per_record[(name, "drawn examples lack their side-by-side picture in evidence/data/examples/")].append(rid)
    for name, ms in low_months.items():
        if ms in (["all"], ["undated"]):
            notes.append(f"{name}: below {a.threshold:.0%} real across all its records")
            continue
        span = ms[0] if len(ms) == 1 else f"{ms[0]} to {ms[-1]}"
        notes.append(f"{name}: {len(ms)} month{'s' if len(ms) > 1 else ''} below {a.threshold:.0%} real ({span})")
    for (name, problem), ids in per_record.items():
        fails.append(f"{name}: {len(ids)} {problem} (e.g. {', '.join(map(str, ids[:3]))})")

    hits = leak_scan(seeds, man.get("product_domains", []))
    for what, where in hits.items():
        fails.append(f"leak scan: {len(where)} {what} (e.g. {'; '.join(where[:3])})")
    scan = man.get("leak_scan") or {}
    if (scan or any(k.get("public") for k in kinds)) and scan.get("hits") != 0:
        fails.append("the contributor's scan against their raw names is missing or not clean")
    if not man.get("selection"):
        fails.append("no selection rule for the seed")

    print(f"# Real data: {man.get('app')} mirroring {man.get('product')}\n")
    print("Collected sources (dataset.json): " + (", ".join(
        f"{i} ({d.date() if d else '?'})" for i, d in source_dates.items()) or "none") + "\n")
    print("| Record kind | Month | real | mixed | filled | synthetic | Check |\n| --- | --- | ---: | ---: | ---: | ---: | --- |")
    for name, m, c, verdict in table:
        print(f"| {name} | {m} | {c['real']} | {c['mixed']} | {c['filled']} | {c['synthetic']} | {verdict} |")
    if local_rows:
        print("\n## Local collection against the seed\n\n| Record kind | Collected locally | Pages | Raw files | Raw size | Months | In the seed | Seed share |\n| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |")
        for name, lc, in_seed in local_rows:
            months = ", ".join(f"{m} {c}" for m, c in sorted((lc.get("by_month") or {}).items())) or "-"
            size = f"{lc.get('raw_bytes', 0) / 1e6:.0f} MB" if lc.get("raw_bytes") else "-"
            share = f"{in_seed / lc['records']:.1%}" if lc.get("records") else "-"
            print(f"| {name} | {lc.get('records', '-')} | {lc.get('pages', '-')} | {lc.get('raw_files', '-')} | {size} | {months} | {in_seed} | {share} |")
    if dists:
        print("\n## Distributions, local collection against the seed\n")
        for name, f, loc_d, seed_d, tvd in dists:
            ls, ss = sum(loc_d.values()) or 1, sum(seed_d.values()) or 1
            top = sorted(set(loc_d) | set(seed_d), key=lambda v: (-loc_d.get(v, 0), v))[:8]
            print(f"- {name}.{f} (distance {tvd:.0%}): " + ", ".join(
                f"{v} {loc_d.get(v, 0) / ls:.0%}→{seed_d.get(v, 0) / ss:.0%}" for v in top))
    print("\n## Seed clocks\n")
    for f, _ in seeds:
        print(f"- {f}: {clocks.get(f, 'not stated')}")
    if samples:
        print("\n## Examples: the saved original page (names masked) beside the stored record, one picture each\n")
        for name, ids in samples.items():
            print(f"- {name}: {', '.join(map(str, ids))}")
    if notes:
        print("\n## Review notes (advisory)")
    for n in notes:
        print(f"\n- {n}")
    print("\n## Evidence checks\n\n" + ("PASS" if not fails else "FAIL\n\n" + "\n".join(f"- {f}" for f in fails)))
    if a.json:
        json.dump({"fails": fails, "notes": notes, "samples": samples,
                   "table": [{"kind": n, "month": m, **dict(c), "check": v} for n, m, c, v in table]},
                  open(a.json, "w"), indent=2)
    if a.html:
        import report_html
        report_html.render(a.html, a.app, man, kinds_view, sorted(dates), local_rows, counts, dists, clocks,
                           seed_files, hits, samples, fails, notes, a.threshold, a.clock_days,
                           lambda value: when(value, zone), clock_checks=clock_checks)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
