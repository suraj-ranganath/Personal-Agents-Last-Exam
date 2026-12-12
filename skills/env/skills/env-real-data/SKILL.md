---
name: env-real-data
description: Plan and check an Environment's real and synthetic data, with provenance checks and advisory comparisons by record kind and month. Use when writing proposal data rows, preparing implementation evidence or reviewing a dataset against its approved scope.
---

# Real data in an Environment dataset

Use public sources to ground an Environment's records, and explain what is synthetic. This skill helps a
contributor and reviewer inspect that evidence: one table of record kinds, one collection manifest, one label
per record, and a reproducible report of the real share by record kind and month.

Review each record kind separately. A weather service is mostly public data; a private notes App may be entirely
synthetic. Private-only datasets need reasons for their classification, but no invented collection date or source.

## Sources of truth

Read these from the repository the PR targets, at its revision. They ask for real source data from around
November 2026 as the anchor where website history is unavailable, with synthetic completion. Repository policy
and the recorded approved scope take precedence. This is an optional evidence tool, not a new PALE merge gate:
its ratio, catalogue-size and freshness defaults flag matters for review, not automatic rejection. Ground
exceptions in the approved scope and source availability. Agree and record new delivery work before changing an
already approved scope; using this skill does not retroactively require collection.

- `docs/submission-evidence.md` (dataset coverage and its report), `docs/app-contribution.md` (the evaluation
  dataset), `docs/review/app-implementation.md` (what the reviewer reproduces), `docs/gui-standard.md` (raw
  material stays local; the delivered GUI carries its data and pictures).
- `proposals/templates/environment-proposal.md`: the "Data and image collection" and "Synthetic data and
  assets" rows, where a proposal plans all of this.

## Evidence and review defaults

1. **List every record kind.** One row per kind the App holds (`references/record-kinds-template.md`): is it published by
   the product or another public source (pages visible without signing in, open government data, published
   price lists or plan terms, public directories), or does it exist only inside one account?
2. **Ground public kinds in real sources.** Aim for real records as the bulk of each relevant public kind, within
   the approved scope and available sources. Private kinds (an account's own bookings, messages, charts, files,
   logs, payments) may stay synthetic, each with its reason. Public reference
   data that private records name is a public kind too: drug labels, nutrition tables, vaccine schedules, test
   reference ranges, weather and tide archives.
3. **Time points.** Collect available public records relevant to the approved scope and document access gaps.
   Earlier periods may be **filled in** from those records, with realistic variation and the label `filled`;
   archived observations remain `real`. Label generated future availability or schedules as synthetic or filled,
   not observed facts. Keep the records' event dates separate from their collection dates.
4. **Share defaults.** For each public kind, the default review expectation is 80% `real` or `mixed` from its
   collection month onward; earlier months also count `filled`. Falling below it is advisory; explain the gap
   against the approved scope and source availability. `--threshold` changes the default. Determine collection
   dates from that kind's source IDs in `local_collection.by_source` and its `real`/`mixed` labels, not unrelated
   sources elsewhere in the App. Public `synthetic` records need a reason; `mixed` records name changed fields
   and why; `filled` records name their basis.
5. **Seed versus local collection, with statistics.** The seed may carry only part of what was collected, because
   one `env.load_seed` request is capped at 2 MiB. The manifest states, per record kind, how much was collected on
   the contributor's machine: records by source and by month, pages, raw files and their total size, collection
   dates, a SHA-256 over the sorted raw file list, and how the seed's records were chosen. `scripts/collect_stats.py`
   writes all of it from the raw folder and one parsed file, so nobody counts by hand.
6. **Catalogue variation.** The default expectation is five records per observed filter value, configurable with
   `--min-per-filter`. Smaller groups are flagged for review, not automatic PALE rejection: a rare value or narrow
   approved scope may be appropriate. A missing declared filter field is an evidence error. Put the product's
   count for the same query beside the App's so reviewers can assess search, filters, sorting and maps.
7. **Anonymised, with two scans to show it.** Invented names for every business and person, addresses moved off
   real buildings, coordinates rounded, no links, IDs or slugs that map back to a real listing, no text that names a
   real place or person. `collect_stats.py` searches the seed for every real name, phone number, URL and ID in the
   contributor's parsed records (`identifying_fields`) and records the result (zero hits) in the manifest; the check also runs its own scan over
   every string in the seed (phone numbers outside 555-0100 to 555-0199, emails and links outside example and test
   domains, and the product's own domains). A brand that is still recognisable from its footprint (its locations,
   its title pattern, its counts) is not anonymous.
8. **Lawful collection.** Respect `robots.txt` and the site's terms; a bot check is not a sign-in, so save pages
   from your own browser session (MHTML) instead of scripting past it. No lived-in signed-in account. Pictures
   ship only under a licence that allows it, and the manifest says which. An approved "no crawling" scope is not
   a failure; agree any proposed collection change with the reviewer and record the revised scope first.
9. **The pages show the real records.** The layout pairs and the ordered screenshots run on a seed that holds
   the real records, not only on a hand-made demo fixture.
10. **Facts are copied; expression is not.** Prices, times, capacities, ratings, counts, dates and terms are
    facts and are kept as published. Descriptions, review text and other prose are someone's expression: rewrite
    them, or ship them only under a licence that allows it, and say which per record kind (`text_policy`:
    `rewritten`, `licensed` or `facts-only`). Reviewers and other people named in the records are invented
    (`people: invented`). Pictures ship under a stated licence (`pictures` in the manifest).
11. **Clock relevance.** State each seed's `virtual_now` in `clocks`. Mark public kinds such as current fares or
    inventory with `time_sensitive: true`. For those kinds only, a clock more than 31 days from their relevant
    collection dates raises an advisory freshness note; `--clock-days` changes that interval. Static reference
    data and private kinds are exempt. Infra still owns simulated time: historical replays and future scenarios
    are valid when their records and visibility rules support them. Do not move the clock just to clear a note.
12. **Examples for review.** The check draws up to three `real` or `mixed` records across the public
    kinds, using the labels file's hash for reproducibility. For each, the contributor commits
    one picture in `evidence/data/examples/<record id>.png`: the original page as saved, with businesses' and
    people's names masked, beside the record as the seed stores it.
    Where the seed holds under a tenth of what was collected for a kind, the manifest also gives the local
    distribution of that kind's key fields (`collect_stats.py` writes it), and the check prints it beside the
    seed's, so a skewed pick shows.

## What the contributor commits

- `evidence/data/record-kinds.md`: the table from `references/record-kinds-template.md`, filled in.
- `contribution/dataset.json`: every source once, using the existing PALE dataset schema. Collected or reused
  sources give their URI, licence and `collection.collected_at`; synthetic sources describe generation and may
  have `collection: null`. The manifest refers to these by `source_id`; nothing is declared twice.
- `evidence/data/real-data.json`: the manifest (`references/real-data.example.json`): record kinds with their
  seed path, date field, public or private, filters, text, people and picture fields; the local collection
  statistics and the selection rule; the local distributions; `time_sensitive` where applicable; the seed clocks;
  the contributor's leak scan where raw identifiers exist; the product's own counts and domains. Recommend
  supplying `timezone`, an IANA counting zone: timestamps are converted to it, and date-only values remain local
  dates. If omitted, the month follows each timestamp's recorded local date.
- `evidence/data/labels.json`: one label per record ID: `real`, `mixed`, `filled` or `synthetic`, with
  `source_id`, `collected_at` and `page_sha256` for `real` and `mixed`, `fields` and `reason` for `mixed`,
  `based_on` for `filled`, and `reason` for `synthetic` records in a public kind.
- `evidence/data/examples/<record id>.png`: one side-by-side picture for each record the check draws (rule 12).
- `evidence/data/real-data-report.md` and `real-data-report.html`: the check's output at the submitted commit.
- The raw pages stay on the contributor's machine (`docs/gui-standard.md:23`); their hashes are in the labels.

This report supplements the coverage report required by `docs/submission-evidence.md`: the full delivered
window, declared counting zone, actual loaded records, monthly/source distribution, provenance and gaps still
need evidence. A real-share result does not establish that coverage or replace the history-loading check.

## Run the check

Run these commands from the repository root. For collected data, first fill the local statistics, distributions
and leak scan on the contributor's machine:

```sh
python3 skills/env/skills/env-real-data/scripts/collect_stats.py --app apps/<app> --raw <raw folder> --parsed <raw folder>/parsed.jsonl --write
```

Then the check, which anyone can rerun from the repository:

```sh
python3 skills/env/skills/env-real-data/scripts/check_real_data.py --app apps/<app> --html apps/<app>/evidence/data/real-data-report.html > apps/<app>/evidence/data/real-data-report.md
```

If the collection helper reports missing pages, restore the files and rerun it before using the report.
It returns a nonzero status and leaves the previous manifest untouched. A reviewer without the local raw
pages can check the submitted statistics and samples but cannot independently reconstruct that scan.

Private-only synthetic datasets skip collection statistics, raw-page scans and collection-date checks.
Document their synthetic sources, classification reasons, labels and selection. The built-in scan still
runs on every seed.

The check loads the named seeds and sources, counts labels by kind and month, compares local and seed
distributions, reviews relevant clock freshness and scans for leaks. Missing or invalid evidence, broken
provenance and detected leaks produce errors and a nonzero exit. This includes missing/invalid declared seed
files or record paths, a public kind with no rows in any seed, and absent declared filter fields.
Ratio, small-filter-group and freshness notes are advisory. Reviewers decide acceptance separately.
`--html` also writes a one-page visual report: the result, evidence errors and review notes, the real share of
each public kind month by month, the local collection beside the seed and the product, the distributions, the
seed clocks on a timeline, and the drawn examples. Commit both (`real-data-report.md` and `.html`) and link the
HTML report from the evidence index.

## For the reviewer

1. Rerun the check at the submitted commit; the tables must match the committed report.
2. Read the record-kinds table against the product: is any kind marked private that the product publishes?
3. Look at the drawn examples: each stored record must carry the facts its saved page shows.
4. Open the pages beside the product's: the records a person sees there must read as real.
5. Use `references/what-does-not-work.md` to separate evidence errors from review questions; resolve advisory
   notes against the approved scope rather than treating their defaults as repository policy.

Examples across products are in `references/examples.md`. To see the check work, run it on the two examples:

```sh
python3 skills/env/skills/env-real-data/scripts/check_real_data.py --app skills/env/skills/env-real-data/scripts/examples/passing-example --html passing.html   # PASS
python3 skills/env/skills/env-real-data/scripts/check_real_data.py --app skills/env/skills/env-real-data/scripts/examples/failing-example --html failing.html   # FAIL: evidence errors
```

`scripts/examples/passing-example-local/` stands for the contributor's own raw folder and parsed file, the input of
`collect_stats.py`; a real one stays on the contributor's machine.
