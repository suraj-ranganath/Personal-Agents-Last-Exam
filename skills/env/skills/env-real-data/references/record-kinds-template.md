# Record kinds: <App name>, mirroring <product>

Collected: <dates, or N/A for private-only synthetic data>. Seed: `<fixture paths>`.
Window: 2025-01-01 to 2026-12-31. Counting timezone: <IANA zone; recommended in `real-data.json`>.

| Record kind | Public? | Time-sensitive? | Source IDs / URLs | Collected locally | In the seed | Real / mixed / filled / synthetic | Reason if synthetic |
| --- | --- | --- | --- | ---: | ---: | --- | --- |
| <e.g. restaurants> | yes | no | <directory source ID / URL> | <1,240> | <100> | <92 / 4 / 0 / 4> | <4: closed since collection> |
| <e.g. available sittings> | yes | yes | <availability source ID / URL> | <18,000> | <2,400> | <2,040 / 0 / 360 / 0> | |
| <e.g. the diner's reservations> | no | no | | | <96> | <0 / 0 / 0 / 96> | the account's own records |

Local collection, per record kind: records by source and by month, pages, raw files and total size, collection dates, and the SHA-256 of the sorted raw file list (also in `real-data.json`).

Set `time_sensitive: true` only for relevant public kinds. Dates for share and freshness comparisons come from
each kind's sources (`local_collection.by_source` and its real/mixed labels), not all sources in the App.

How the seed was chosen from the local collection: <one paragraph>.

The product's own count for the same query: <e.g. 667 restaurants, Los Angeles, Dec 8 2026, 7 pm, 2 people>.

Advisory notes and exceptions: <explain low real shares, small filter groups or freshness gaps using the approved
scope and source availability>. The full-window coverage and loading evidence remains separately required.
