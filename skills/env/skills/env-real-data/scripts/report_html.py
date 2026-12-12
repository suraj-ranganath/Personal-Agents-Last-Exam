"""One-page visual report for check_real_data.py. Standard library only; inline SVG and CSS, no scripts.

Forms, by the job each part does:
  status          hero figure + status chip with icon and label (never colour alone)
  key numbers     stat tiles
  kind x month    one row of 100% columns per public kind: real, mixed, filled, synthetic (one-hue ordinal ramp
                  plus gray), with an advisory share line and below-guide markers
  local vs seed   small multiples of horizontal bars, one scale per kind: on the product, collected, in the seed
  distributions   dumbbells: local share -> seed share per value
  clocks          a timeline: collection dates, seed clocks and time-sensitive collection advisories
  examples        the drawn records' side-by-side pictures
  table view      every count, for screen readers and for copying
"""
import html, os
from datetime import datetime, timedelta, timezone

RAMP = {"real": "#184f95", "mixed": "#2a78d6", "filled": "#86b6ef", "synthetic": "#c3c2b7", "unlabelled": "#e1e0d9"}
NAMES = {"real": "real", "mixed": "real, fields changed", "filled": "filled from real", "synthetic": "synthetic",
         "unlabelled": "no label"}
GOOD, CRITICAL, ADVISORY = "#0ca30c", "#d03b3b", "#a56a00"

CSS = """
.viz-root{color-scheme:light;--surface-1:#fcfcfb;--page:#f9f9f7;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;
 --grid:#e1e0d9;--axis:#c3c2b7;--ring:rgba(11,11,11,.10);--wash:#cde2fb}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;
 --surface-1:#1a1a19;--page:#0d0d0d;--ink:#f0efec;--ink2:#c3c2b7;--muted:#898781;--grid:#2c2c2a;--axis:#383835;
 --ring:rgba(255,255,255,.10);--wash:#184f95}}
body.viz-root{margin:0;background:var(--page);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink)}
.wrap{max-width:1120px;margin:0 auto;padding:28px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:0 0 12px}
.sub{color:var(--ink2);margin:0 0 20px}
.card{background:var(--surface-1);border:1px solid var(--ring);border-radius:12px;padding:20px;margin:0 0 16px;
 box-shadow:0 1px 2px rgba(0,0,0,.04)}
.hero{display:flex;align-items:center;gap:28px;flex-wrap:wrap}
.hero .big{font-size:56px;font-weight:600;line-height:1}
.hero .cap{color:var(--ink2)}
.chip{display:inline-flex;align-items:center;gap:8px;font-weight:600;font-size:18px;padding:6px 14px;border-radius:999px;color:#fff}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:18px}
.tile{border:1px solid var(--ring);border-radius:10px;padding:12px 14px}
.tile .v{font-size:26px;font-weight:600}.tile .l{color:var(--ink2);font-size:13px}
.legend{display:flex;gap:16px;flex-wrap:wrap;color:var(--ink2);font-size:13px;margin:0 0 10px}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.kindrow{margin:0 0 14px}.kindrow .n{font-weight:600}.kindrow .s{color:var(--ink2);font-size:13px}
.private{color:var(--ink2)}
.fails li{margin:4px 0}.ic{font-weight:700;margin-right:6px}
.ex{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.ex figure{margin:0;border:1px solid var(--ring);border-radius:8px;overflow:hidden;background:var(--page)}
.ex img{width:100%;display:block}.ex figcaption{padding:6px 10px;font-size:13px;color:var(--ink2)}
.missing{padding:30px 10px;text-align:center;color:#d03b3b}
table{border-collapse:collapse;font-size:12px;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid var(--grid);padding:3px 8px;text-align:right}th:first-child,td:first-child{text-align:left}
svg text{font-family:system-ui,-apple-system,"Segoe UI",sans-serif}
"""


def e(x):
    return html.escape(str(x))


def fmt(n):
    return f"{n:,}" if isinstance(n, int) else str(n)


def months_between(first, last):
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def kind_columns(kv, months, threshold):
    """One public kind: shares and a review guide, never an acceptance verdict."""
    first_collected = kv.get("first_collected")
    cw, gap, h, top, left = 16, 3, 72, 6, 34
    width = left + len(months) * (cw + gap) + 46
    parts = [f'<svg width="{width}" height="{h + 54}" role="img" aria-label="{e(kv["name"])} by month">']
    for frac in (0, 0.5, 1):
        y = top + h - frac * h
        parts.append(f'<line x1="{left}" x2="{width - 30}" y1="{y}" y2="{y}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4}" font-size="10" fill="var(--muted)" text-anchor="end">{int(frac * 100)}%</text>')
    yt = top + h - threshold * h
    parts.append(f'<line x1="{left}" x2="{width - 30}" y1="{yt}" y2="{yt}" stroke="var(--ink2)" stroke-width="1"/>')
    parts.append(f'<text x="{width - 4}" y="{yt + 4}" font-size="10" fill="var(--ink2)" text-anchor="end">{int(threshold * 100)}%</text>')
    for i, m in enumerate(months):
        x = left + i * (cw + gap)
        c = kv["by_month"].get(m, {})
        n = sum(c.values())
        if not n:
            parts.append(f'<rect x="{x}" y="{top + h - 2}" width="{cw}" height="2" fill="var(--grid)"><title>{m}: no records</title></rect>')
        else:
            y = top + h
            for lab in ("real", "mixed", "filled", "synthetic", "unlabelled"):
                v = c.get(lab, 0)
                if not v:
                    continue
                hh = v / n * h
                y -= hh
                parts.append(f'<rect x="{x}" y="{y:.1f}" width="{cw}" height="{max(hh - 1, 0.5):.1f}" fill="{RAMP[lab]}" rx="1">'
                             f'<title>{m}: {NAMES[lab]} {v} of {n}</title></rect>')
            ok_share = (c.get("real", 0) + c.get("mixed", 0)) / n if (m in ("all", "undated") or not first_collected or m >= first_collected) else \
                (c.get("real", 0) + c.get("mixed", 0) + c.get("filled", 0)) / n
            if ok_share < threshold:
                parts.append(f'<text x="{x + cw / 2}" y="{top + h + 14}" font-size="11" fill="{ADVISORY}" text-anchor="middle" font-weight="700">△'
                             f'<title>{m}: below the {int(threshold * 100)}% advisory guide</title></text>')
        if m.endswith(("-01", "-04", "-07", "-10")):
            lab = m[2:4] + "/" + m[5:7]
            parts.append(f'<text x="{x + cw / 2}" y="{top + h + 30}" font-size="10" fill="var(--muted)" text-anchor="middle">{lab}</text>')
        if first_collected and m == first_collected:
            parts.append(f'<text x="{x + cw}" y="{top + h + 42}" font-size="10" fill="var(--ink2)" text-anchor="end">collected ▲</text>')
    parts.append("</svg>")
    return "".join(parts)


def undated_bar(kv):
    c, n = kv["total"], sum(kv["total"].values()) or 1
    out, x = ['<svg width="560" height="34" role="img">'], 0
    for lab in ("real", "mixed", "filled", "synthetic", "unlabelled"):
        v = c.get(lab, 0)
        if not v:
            continue
        w = v / n * 560
        out.append(f'<rect x="{x:.1f}" y="2" width="{max(w - 2, 1):.1f}" height="28" rx="4" fill="{RAMP[lab]}"><title>{NAMES[lab]} {v} of {n}</title></rect>')
        if w > 46:
            ink = "#0b0b0b" if lab in ("filled", "synthetic", "unlabelled") else "#ffffff"
            out.append(f'<text x="{x + 8:.1f}" y="21" font-size="12" fill="{ink}">{NAMES[lab] if w > 140 else ""} {v / n:.0%}</text>')
        x += w
    out.append("</svg>")
    return "".join(out)


def local_bars(name, lc, in_seed, product):
    rows = [("on the product", product, "#c3c2b7"), ("collected locally", lc.get("records"), "#86b6ef"), ("in the seed", in_seed, "#2a78d6")]
    rows = [r for r in rows if isinstance(r[1], int)]
    top = max(v for _, v, _ in rows) or 1
    out = [f'<svg width="520" height="{len(rows) * 26 + 6}" role="img" aria-label="{e(name)}: product, local, seed">']
    for i, (lab, v, col) in enumerate(rows):
        y = 4 + i * 26
        w = max(v / top * 300, 2)
        out.append(f'<text x="0" y="{y + 14}" font-size="12" fill="var(--ink2)">{lab}</text>')
        out.append(f'<rect x="130" y="{y + 2}" width="{w:.1f}" height="16" rx="4" fill="{col}"><title>{lab}: {v:,}</title></rect>')
        out.append(f'<text x="{136 + w:.1f}" y="{y + 15}" font-size="12" fill="var(--ink)">{v:,}</text>')
    out.append("</svg>")
    return "".join(out)


def dumbbells(loc, seed):
    ls, ss = sum(loc.values()) or 1, sum(seed.values()) or 1
    keys = sorted(set(loc) | set(seed), key=lambda v: (-loc.get(v, 0), v))[:10]
    top = max([loc.get(k, 0) / ls for k in keys] + [seed.get(k, 0) / ss for k in keys] + [0.01])
    out = [f'<svg width="600" height="{len(keys) * 22 + 8}" role="img">']
    for i, k in enumerate(keys):
        y = 12 + i * 22
        a, b = loc.get(k, 0) / ls, seed.get(k, 0) / ss
        xa, xb = 150 + a / top * 300, 150 + b / top * 300
        out.append(f'<text x="0" y="{y + 4}" font-size="12" fill="var(--ink2)">{e(k)[:22]}</text>')
        out.append(f'<line x1="150" x2="450" y1="{y}" y2="{y}" stroke="var(--grid)" stroke-width="1"/>')
        out.append(f'<line x1="{xa:.1f}" x2="{xb:.1f}" y1="{y}" y2="{y}" stroke="var(--axis)" stroke-width="2"/>')
        out.append(f'<circle cx="{xa:.1f}" cy="{y}" r="5" fill="#86b6ef" stroke="var(--surface-1)" stroke-width="2"><title>{e(k)}: local {a:.0%}</title></circle>')
        out.append(f'<circle cx="{xb:.1f}" cy="{y}" r="5" fill="#2a78d6" stroke="var(--surface-1)" stroke-width="2"><title>{e(k)}: seed {b:.0%}</title></circle>')
        out.append(f'<text x="462" y="{y + 4}" font-size="11" fill="var(--ink2)">{a:.0%} → {b:.0%}</text>')
    out.append("</svg>")
    return "".join(out)


def timeline(dates, clocks, seed_files, days, clock_checks=None):
    checks = clock_checks or []
    advisory_dates = sorted({d for check in checks for d in check["dates"]})
    shown_dates = sorted(set(dates) | set(advisory_dates))
    pts = shown_dates + [c for c in clocks.values() if c]
    if not pts:
        return "<p>No collection dates or seed clocks stated.</p>"
    lo = min(pts + [datetime(2025, 1, 1, tzinfo=timezone.utc)]) - timedelta(days=20)
    hi = max(pts + [datetime(2026, 12, 31, tzinfo=timezone.utc)]) + timedelta(days=40)
    W, L = 1000, 20
    X = lambda d: L + (d - lo).total_seconds() / (hi - lo).total_seconds() * (W - 2 * L)
    out = [f'<svg width="{W}" height="{80 + 18 * len(seed_files)}" role="img" aria-label="collection dates and seed clocks">']
    out.append(f'<line x1="{L}" x2="{W - L}" y1="40" y2="40" stroke="var(--axis)" stroke-width="1"/>')
    y, m = lo.year, lo.month
    while datetime(y, m, 1, tzinfo=timezone.utc) <= hi:
        d = datetime(y, m, 1, tzinfo=timezone.utc)
        if d >= lo and m in (1, 4, 7, 10):
            out.append(f'<line x1="{X(d):.1f}" x2="{X(d):.1f}" y1="36" y2="44" stroke="var(--axis)"/>'
                       f'<text x="{X(d):.1f}" y="58" font-size="10" fill="var(--muted)" text-anchor="middle">{y % 100:02d}/{m:02d}</text>')
        m += 1
        if m == 13:
            y, m = y + 1, 1
    for d in advisory_dates:
        a, b = X(d - timedelta(days=days)), X(d + timedelta(days=days))
        out.append(f'<rect x="{a:.1f}" y="30" width="{b - a:.1f}" height="20" fill="var(--wash)" opacity=".6"><title>time-sensitive collection advisory ±{days} days</title></rect>')
    for d in shown_dates:
        out.append(f'<path d="M{X(d):.1f} 32 l6 8 -6 8 -6 -8z" fill="#184f95"><title>collected {d.date()}</title></path>')
    for i, f in enumerate(seed_files):
        c = clocks.get(f)
        yy = 76 + 18 * i
        if not c:
            out.append(f'<text x="{L}" y="{yy}" font-size="12" fill="var(--ink2)">• {e(f)}: clock not stated or invalid</text>')
            continue
        relevant = [check for check in checks if check["seed"] == f]
        outside = any(not check["ok"] for check in relevant)
        col = ADVISORY if outside else GOOD if relevant else "var(--ink2)"
        symbol = "△" if outside else "✓" if relevant else "•"
        out.append(f'<circle cx="{X(c):.1f}" cy="40" r="6" fill="{col}" stroke="var(--surface-1)" stroke-width="2"><title>{e(f)} clock {c.date()}</title></circle>')
        out.append(f'<text x="{L}" y="{yy}" font-size="12" fill="var(--ink2)"><tspan fill="{col}" font-weight="700">{symbol}</tspan> {e(f)}: clock {c.date()}</text>')
    out.append("</svg>")
    if checks:
        out.append("<ul>")
        for check in checks:
            outcome = "within" if check["ok"] else "outside"
            out.append(f'<li>{e(check["kind"])} · {e(check["seed"])}: {outcome} the ±{days}-day collection advisory.</li>')
        out.append("</ul>")
    out.append("<p>Clock proximity is advisory for time-sensitive kinds. Clocks without a relevant check are shown neutrally.</p>")
    return "".join(out)


def render(out_path, app_dir, man, kinds, dates, local_rows, counts, dists, clocks_raw, seed_files,
           hits, samples, fails, notes, threshold, clock_days, parse_when, *, clock_checks=None):
    clocks = {f: parse_when(v) for f, v in (clocks_raw or {}).items()}
    public = [k for k in kinds if k["public"]]
    private = [k for k in kinds if not k["public"]]
    months = sorted({m for k in public for m in k["by_month"] if m not in ("all", "undated")})
    if months:
        months = months_between(min(months[0], "2025-01"), max(months[-1], "2026-12"))
    def split(k):
        now, early = {}, {}
        first_collected = k.get("first_collected")
        for m, c in k["by_month"].items():
            dst = now if (m in ("all", "undated") or not first_collected or m >= first_collected) else early
            for lab, v in c.items():
                dst[lab] = dst.get(lab, 0) + v
        return now, early
    now_n = now_r = early_n = early_r = 0
    for k in public:
        now, early = split(k)
        now_n += sum(now.values()); now_r += now.get("real", 0) + now.get("mixed", 0)
        early_n += sum(early.values()); early_r += early.get("real", 0) + early.get("mixed", 0) + early.get("filled", 0)
    hero = f"{now_r / now_n:.0%}" if now_n else "-"
    early_txt = f"{early_r / early_n:.0%}" if early_n else "-"
    ok = not fails
    chip = (f'<span class="chip" style="background:{GOOD}">✓ PASS</span>' if ok else
            f'<span class="chip" style="background:{CRITICAL}">✕ FAIL · {len(fails)} problem{"s" if len(fails) != 1 else ""}</span>')
    leak = sum(len(v) for v in hits.values())
    tiles = [(early_txt, "real, mixed or filled, months before each kind's collection"),
             (fmt(sum(k["count"] for k in public)), "public records in the seed"),
             (fmt(sum(lc.get("records", 0) for _, lc, _ in local_rows)) if local_rows else "none", "collected locally"),
             (fmt(leak), "leaks found by the scan"),
             (fmt(len(private)), "private kinds, synthetic by design")]
    H = [f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Real data: {e(man.get("app"))}</title>'
         f'<style>{CSS}</style><body class="viz-root"><div class="wrap">',
         f'<h1>Real data · {e(man.get("app"))} mirroring {e(man.get("product"))}</h1>',
         f'<p class="sub">Collection dates: {", ".join(str(d.date()) for d in dates) or "not stated"} · seed {", ".join(map(e, seed_files)) or "not stated"}</p>',
         '<div class="card"><div class="hero">', chip,
         f'<div><div class="big">{hero}</div><div class="cap">real or mixed among public records, excluding known historical months</div></div></div>',
         '<p>PASS means the automated evidence checks passed; it is not acceptance of the Environment. Share, filter-size and clock-proximity guidance is advisory.</p>',
         '<div class="tiles">' + "".join(f'<div class="tile"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l in tiles) + "</div></div>"]
    if fails:
        H.append('<div class="card"><h2>What fails</h2><ul class="fails">' +
                 "".join(f'<li><span class="ic" style="color:{CRITICAL}">✕</span>{e(f)}</li>' for f in fails) + "</ul></div>")
    H.append('<div class="card"><h2>Real share by record kind and month</h2><div class="legend">' +
             "".join(f'<span><i class="sw" style="background:{RAMP[k]}"></i>{NAMES[k]}</span>' for k in ("real", "mixed", "filled", "synthetic")) +
             f'<span><b style="color:{ADVISORY}">△</b> below the {int(threshold * 100)}% advisory guide</span></div>')
    if not public:
        H.append('<p>No public record kinds to chart.</p>')
    for k in public:
        dated = any(m not in ("all", "undated") for m in k["by_month"])
        cutoff = k.get("first_collected")
        collection_note = (f'Collection starts {e(cutoff)} for this kind.' if cutoff else
                           'Collection date not available for this kind; only real and mixed count toward the share.')
        H.append(f'<div class="kindrow"><div class="n">{e(k["name"])} <span class="s">{fmt(k["count"])} records</span></div>' +
                 (kind_columns(k, months, threshold) if dated else undated_bar(k)) +
                 f'<div class="s">{collection_note}</div></div>')
    if private:
        H.append('<p class="private">Private, synthetic by design: ' +
                 "; ".join(f'<b>{e(k["name"])}</b> ({fmt(k["count"])}): {e(k.get("reason") or "no reason given")}' for k in private) + "</p>")
    H.append("</div>")
    if local_rows:
        H.append('<div class="card"><h2>Collected locally, against the seed and the product</h2>')
        for name, lc, in_seed in local_rows:
            prod = (counts.get(name) or {}).get("count")
            months_txt = ", ".join(f"{m} {c:,}" for m, c in sorted((lc.get("by_month") or {}).items()))
            size = f'{lc.get("raw_bytes", 0) / 1e6:.0f} MB' if lc.get("raw_bytes") else "size not given"
            H.append(f'<div class="kindrow"><div class="n">{e(name)}</div>{local_bars(name, lc, in_seed, prod)}'
                     f'<div class="s">{fmt(lc.get("pages", "?"))} pages · {fmt(lc.get("raw_files", "?"))} raw files · {size} · by month: {e(months_txt) or "not given"}</div></div>')
        if man.get("selection"):
            H.append(f'<p class="s"><b>How the seed was chosen:</b> {e(man["selection"])}</p>')
        H.append("</div>")
    if dists:
        H.append('<div class="card"><h2>Distributions, local collection → seed</h2><div class="legend">'
                 '<span><i class="sw" style="background:#86b6ef"></i>local collection</span><span><i class="sw" style="background:#2a78d6"></i>seed</span></div>')
        for name, f, loc, seed, tvd in dists:
            H.append(f'<div class="kindrow"><div class="n">{e(name)}.{e(f)} <span class="s">distance {tvd:.0%}</span></div>{dumbbells(loc, seed)}</div>')
        H.append("</div>")
    H.append(f'<div class="card"><h2>Seed clocks against the collection</h2>{timeline(dates, clocks, seed_files, clock_days, clock_checks)}</div>')
    if samples:
        rel = os.path.relpath(os.path.join(app_dir, "evidence/data/examples"), os.path.dirname(os.path.abspath(out_path)))
        H.append('<div class="card"><h2>Drawn examples: saved page (names masked) beside the stored record</h2><div class="ex">')
        for name, ids in samples.items():
            for rid in ids:
                src = next((f"{rel}/{rid}{x}" for x in (".png", ".jpg", ".jpeg")
                            if os.path.exists(os.path.join(app_dir, "evidence/data/examples", f"{rid}{x}"))), None)
                body = f'<img src="{e(src)}" alt="{e(name)} {e(rid)}">' if src else f'<div class="missing">✕ picture missing</div>'
                H.append(f'<figure>{body}<figcaption>{e(name)} · {e(rid)}</figcaption></figure>')
        H.append("</div></div>")
    rows = "".join(f'<tr><td>{e(k["name"])}</td><td>{e(m)}</td>' + "".join(f'<td>{c.get(l, 0)}</td>' for l in ("real", "mixed", "filled", "synthetic")) + "</tr>"
                   for k in kinds for m, c in sorted(k["by_month"].items()))
    H.append('<div class="card"><details><summary>Table view: every count</summary><table><tr><th>Kind</th><th>Month</th>'
             '<th>real</th><th>mixed</th><th>filled</th><th>synthetic</th></tr>' + rows + "</table></details></div>")
    if notes:
        H.append('<div class="card"><h2>Advisory notes</h2><ul>' + "".join(f"<li>{e(n)}</li>" for n in notes) + "</ul></div>")
    H.append("</div></body></html>")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("".join(H))
