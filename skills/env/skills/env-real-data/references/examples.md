# Record kinds across products

Ask whether a source publishes the kind, whether it exists only inside an account, and whether private records
refer to public data. These are source candidates within the approved scope, not requirements to add features
or collect inaccessible data. Real-share, filter-size and freshness defaults are advisory.

| Product mirrored | Public source candidates | Synthetic (private), with the reason | Watch for |
| --- | --- | --- | --- |
| Restaurant reservations (OpenTable) | restaurants, cuisine, neighbourhood, price band, hours, deposit and minimum terms, menus, rating and review count, private rooms | the diner's reservations, receipts, plans, guests, messages | compare the same query's counts; mark current availability `time_sensitive: true` |
| Campground reservations (Recreation.gov) | campgrounds, site attributes, fees by site and season, seasons, booking windows, rules, alerts and closures | the camper's account, reservations, payments, equipment, companions | other bookers' claims: availability is public now, past nights are not; calibrate claims on saved availability pages |
| Rentals (Zillow Rentals) | listings: rent, fees, deposit, unit facts, availability, lease terms, amenities, photos where licensed | the renter's searches, tours, applications, documents, lease, ledger | applications and leases reach real landlords: those pages are not captured as references |
| Weather (NWS) | forecast issuances, observations, alerts | the user's places and subscriptions | almost the whole dataset is public, so real is the bulk of all records |
| Patient portal (MyChart) | provider directory, clinic locations and hours, plans and network status, visit types, billing policy; drug labels, vaccine schedules, test reference ranges | the chart: messages, visits, claims, payments, results, medications, allergies, letters | assess public kinds separately from the private chart |
| Health-plan member app (UnitedHealthcare) | plan terms (Summary of Benefits and Coverage), provider directory, drug list and tiers | the household's claims, explanations of benefits, prior authorizations, appeals | new plan terms regenerate every amount |
| Training log (Strava) | public challenges, public segments | the athlete's activities, privacy settings, follows | document challenge selection; generated earlier series are labelled `filled` |
| Password manager (Bitwarden) | breach notices, if included: dates and exposed data types, site mapped to `.example` | vault items, revisions, shares, emergency access | a vault-only scope can be entirely private and synthetic |
| Personal notes | none required for a private-notes scope | notes, revisions, tags, shares | no collection date or raw-pages scan is needed when there are no public records or raw identifiers |
| Cloud storage (iCloud or Dropbox, one of them) | plans: storage, price, family limit, retention and version windows, upload limits; earlier price schedules where retrievable | the account's files, photos, backups, shares, charges | each period's charge uses the price in force then |
| Medication reminders (Medisafe) | drug names, forms, strengths, instructions and interactions from public labels | the person's medicine list, dose logs, caregivers, reports | rules derived from labels say they are a simplification, not medical advice |
| Class booking (ClassPass) | studios' weekly timetables, class lengths, credit prices, amenities, rating and review count | the member's reservations, waitlists, receipts | record anonymisation changes; mark current prices and availability time-sensitive |
| Parks and recreation registration (ActiveNet) | the activity catalogue: programs, sites, fees, capacities, registration windows, notes | the household's members, passes, enrolments | distinguish valid historical closures from accidental clock or cutoff mismatches |
