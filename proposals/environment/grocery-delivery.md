# Environment Track proposal

Proposed PR title: `[Environment Proposal] [Shopping & groceries] FreshCart grocery delivery (Instacart-inspired)`

## 1. App and domains

- **Authors / GitHub handles (required):** Baiyu Chen (@Breezelled), original author of PR #37, and Suraj Ranganath (@suraj-ranganath), co-author and continuing implementer. The proposed new PR says “Continues #37”. The original contributor has been inactive since 2026-11-23 and is invited to review or co-own the work. This revision addresses Chenngzz's November 23 review, including how a scenario can target an order before checkout. [Original proposal](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/37)
- **Reference app or website / URL (required):** FreshCart is an independently branded grocery delivery App. Its storefront, checkout and order tracking follow the public [Instacart](https://www.instacart.com/) shopping experience.
- **Primary domain (required):** Shopping & groceries
- **Secondary domains (optional):** None

### Domain names

The grocery workflows use the [Environment domain list](../../README.md#environment-domains).

## 2. What you plan to build

**✍️ Your answer (required):** A household can buy its usual groceries, scale a recipe to available packs, and revise an order when the shopper finds an item out of stock. The agent can inspect what the household usually buys, what a replacement contains, how much food it yields, and what the change will cost before confirming it.

1. **Account, membership and delivery windows.** Read addresses, masked payment methods, membership benefits and the household's default replacement policy. The default membership display name is FreshPlus. Task #38 can set `membership.tier_name` to FreshPass to match its persona. Compare stores by opening hours, markup policy, minimum basket, delivery fees and remaining capacity by window. A store can offer one-hour windows, weekend delivery and priority windows with a surcharge.
2. **Catalog and Buy It Again.** Search by aisle, brand, price or dietary tag. Search cards show price, short pack label, rating and sponsorship. Product detail gives metric pack size, culinary yield, unit price, nutrition, ingredients, declared allergens, cross-contact notes and current stock. For example, a jar sold by weight may yield seven tablespoons. Buy It Again shows dated purchases and counts for both frequent staples and one-off purchases. An agent can use ingredients and household history to choose between superficially similar products.
3. **Lists, cart and checkout.** A shared list preserves who added each line and when. Add whole packs to the cart, apply a promo, and set each line to `shopper_best_match`, `specific_backup` with a `backup_sku_id`, or `refund_item`. Select a masked payment method and delivery window. The checkout preview shows pack quantities, discounts, pre-tax post-promo `merchandise_subtotal`, delivery and small-basket fees, service fee, tax and `estimated_total`, all calculated in integer cents. A short slot hold gives the household time to confirm. Store minimums, an ineligible or expired promo, and an invalid or unavailable backup produce actionable errors.
4. **Fulfillment, substitutions, changes and issues.** A scheduled order allows edits to items, quantities, rules and window. During shopping, the substitution review shows the original and offered SKUs, ingredients, available packs, deadline and revised fees. The agent may approve, swap SKU or refund the line, and can preview a permitted basket or quantity adjustment before dispatch. Cancellation is free before shopping and quotes any applicable fee thereafter. Order history retains confirmed contents, adjustments and the delivered itemized receipt. A household may report a wrong or missing line within seven days of delivery and read back the issue and any credit.

The same App serves three dependent tasks. Each task supplies its own seed, fee schedule, slot rules and substitution policy. None requires a code fork or embeds the task's answer in FreshCart.

| Task | Household need | Seed fields and observable behavior |
| --- | --- | --- |
| #38, @Breezelled | Infer staples from 12 or more weekly orders. Compare yields, ingredients, allergens and cross-contact notes across about 280 SKUs. Repair an order after a shopper alert. | Seed dated orders, catalog detail, line rules and `fee_schedule`. Delivery is free at a merchandise subtotal of $50.00 or more, otherwise $7.99. A small-basket fee applies below $20.00, with percentage service fee and tax configured separately. `orders.shopping_started` and `orders.substitution_proposed` lead to review and a Mail alert. A substitution taking the subtotal below $50.00 restores the delivery fee even if the displayed total already exceeds $50.00. Order changes and the final receipt expose the recalculation. |
| #52, @RuihongY | Buy whole packs within a weekly budget, control substitutions per order and reorder for Saturday or Sunday. | Set account `substitution_mode` to `allow_all`, `no_substitutions` or `per_item`, overridable at checkout. Quantities count packs, with size and yield shown and fractional packs rejected. Per-store `slot_rules` give `cutoff_local_time` and `lead_days`. For example, before cutoff the first next-day window starts at 10:00. At or after cutoff the earliest window is two days after the order date. Requests outside the rule return `slot_unavailable`. Preview shows subtotal, fees, tax, total and an informational `weekly_budget_cents` hint that never blocks checkout. Weekend windows and order history load from seed. The scenario sets its clock in 2027 and loads earlier history. |
| #75, @suraj-ranganath | Inspect a shared list, trace saved-card choices and attempts, and adjust a confirmed order. | Seed about 14 past orders, masked methods and list lines with `added_by` and `added_at`. Agent edits use `lists.update`. Infra applies the same list update through `lists.line_added`, preserving line provenance. Preview shows the selected method's per-transaction limit beside the price without charging. Seed a Saturday-morning slot with Friday 20:00 cutoff, a flat per-order delivery fee and zero tax. `fee_schedule` sets `delivery_fee_cents`, nullable `free_delivery_threshold_cents`, `small_basket_fee_cents` and its threshold, `service_fee_bps` and `tax_bps`. Order read-back links the original confirmation and authorization to subsequent adjustments, including a $0.40 incremental authorization on that same order. |

## 3. Potential app connections

- **Internal personal apps (required):** FreshCart sends confirmations, substitution prompts, cancellations, itemized receipts and issue-credit notices to Mail 1.3.0 when present. Tasks #38 and #75 require Mail because the agent reads those messages. Calendar, Notes and Messages are optional task-side tools for availability, recipes and household conversations. Calendar 1.3.0 receives no messages from other Apps. After confirmation the agent can create the entry with `calendar.create` or `calendar.import_ics`. Reminders is outside v1 and can be reconsidered after #191 merges. Tasks 1.0.0 stores `due_at` as data only. [App integration contracts](../../docs/app-integrations.md)
- **Other apps and websites (required):** Keelcard is optional for checkout and subsequent price increases. Offer its payment-method kind only when Keelcard is present. Other methods and the rest of the checkout flow remain available in a standalone run. FreshCart publishes `channel.card.authorization` using `urn:pale:card-authorization-message:1`, with an authorization key scoped to the order and attempt. Infra supplies Keelcard's business decision through `payment.authorization_decided`. A transport acknowledgement alone cannot approve checkout. A decline displays the reason and points to the card's spend controls. FreshCart itself charges nothing. [Keelcard contract, PR #87](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/87)

### Integration details

- **Operations and access (required):** The following are the agent-facing MCP tools. R reads business state, P previews it, and W writes it. The browser is the agent-facing computer-use surface. There is no reviewer console.

| Area | R or P | W |
| --- | --- | --- |
| Stores and catalog | `stores.list`, `stores.get`, `stores.windows`, `products.search`, `products.get`, `products.buy_again` | |
| Lists and cart | `lists.list`, `lists.get`, `cart.get` | `lists.update`, `cart.add`, `cart.update_item`, `cart.remove_item`, `cart.set_replacement`, `cart.apply_promo`, `cart.clear` |
| Payment and account | `payments.list`, `account.get` | `payments.select`, `account.update_preferences` |
| Orders | `orders.list`, `orders.get` (R). `orders.preview`, `orders.preview_change`, `orders.respond_substitution` in preview mode (P) | `orders.confirm`, `orders.confirm_change`, `orders.respond_substitution` in apply mode, `orders.report_issue` |

Only Infra can call `env.reset`, `env.load_seed`, `env.apply_event`, `env.snapshot`, `env.validate_bundle` and `env.advance_time`. These operations are unavailable to the agent.

Previews write only ephemeral run-state holds. `orders.confirm` consumes a valid `preview_id`. For `kind` equal to `modify` or `cancel`, `orders.preview_change` returns `change_preview_id`, new total, delta, cancellation fee, `requires_approval` and expiry. A total increase or cancellation fee requires approval of those terms before `orders.confirm_change`. For a substitution that raises the fee-inclusive total, `orders.respond_substitution` in preview mode supplies a `change_preview_id` required in apply mode. FreshCart enforces these gates in the confirm tools. Cart edits, cost-neutral replacement-rule edits, zero-fee pre-shopping cancellation via `orders.confirm_change`, refund-line responses, other substitutions keeping or lowering the total, and issue reports take effect directly. If a line refund would itself raise the payable total through a fee, the total-increase gate applies.

Every business write carries a Core `request_id` and a business `idempotency_key`, using the preview ID for a preview-backed confirmation. Repeating the same request or business key for the same action returns its original result. A fresh write with stale `expected_version` is rejected. An expired preview returns `preview_expired`. Changed stock, price or window terms after preview return a conflict and require a fresh preview. Successful writes return a receipt and version.

- **State and lifecycle (required):** App state holds stores, catalog, fee and promo schemas. Account state holds membership, addresses, masked payment methods, lists, past orders, and default replacement and substitution policies. Run state holds the cart, previews and holds, order milestones, payment selections and checkout attempts, notice and event logs, and uses the Core clock. The payment-method selection log retains abandoned selections. The checkout attempts log retains approved, declined and abandoned attempts. Superseding a selection or leaving an attempt unconfirmed until its hold expires identifies abandonment. A read projects expired attempts as abandoned, and the next applicable write persists their logical expiry time. Snapshots expose outstanding attempts at session end. Correlate these records to Core receipts and execution records by request, attempt and authorization IDs. Count replays once and capture evidence before reset.

Seed validation checks cent values, pack counts, capacity, dates, sequence bounds and foreign keys. `reset_scope: app_instance` restores byte-identical initial business state and seed clock, clears previews, holds and run logs, and leaves previously delivered emails in Mail. Tasks can supply dated history and receipts through the seed schema. All seeded household history starts on or after 2025-01-01, with most records from 2026-01-01 onward. A task's first-session clock is on or after 2026-01-01.

Order status is never stored. It is a pure function of milestone facts and `ctx.virtual_now`. Events record `shopping_started_at`, a stock-out with a proposed substitute and `decision_deadline`, a delay with its revised window, `dispatched_at` or `delivered_at`. For missing milestones, `fulfillment_profile` supplies default offsets from the effective delivery window. Explicit milestone times take precedence. Reads derive `scheduled`, `shopping`, `action_required`, `out_for_delivery`, `delivered` or `cancelled` from the facts effective at the observed instant.

`env.advance_time` moves the clock and calls no App code. Reads compute preview and hold expiry, substitution timeout, window delays, cutoff eligibility and the seven-day issue deadline from virtual time. A newly effective, unpersisted outcome reads back with `settled: false`. Reads never change business state or send mail. The next write on that order or next applied event settles due effects idempotently, using each effect's logical timestamp. For an unanswered proposal, `shopper_best_match` accepts the offered SKU, `specific_backup` uses the designated backup and `refund_item` refunds the line. A no-substitutions order refunds unavailable lines. Reprice the merchandise and recompute delivery and other fees under the order's schedule. Prefer the task-scripted `proposed_sku_id`. If omitted, choose an available SKU with the same category and dietary tags, closest unit price, then lowest `sku_id` to break ties. Refund if no eligible replacement exists. [Runtime clock contract](../../docs/runtime-time.md)

- **Events and notifications (required):** Accepted scenario operations are `inventory.stock_changed`, `lists.line_added`, `orders.shopping_started`, `orders.substitution_proposed`, `delivery.window_delayed`, `orders.dispatched`, `orders.delivered`, `payment.authorization_decided`, `promo.expired`, `account.session_expired` and `account.session_restored`. Infra supplies the schedule. Order lifecycle events record milestone facts only. Initial card decisions identify a pending checkout by authorization key. Adjustment decisions also reference the existing order.

Order IDs follow `ord_<account_id>_<NNNN>`, a zero-padded per-account sequence continuing after the highest seeded history order. The seed field `order_sequence_start` defaults to seeded order count plus one. For noncontiguous history, supply a start above the highest seeded suffix. With 14 seeded orders, task authors can target `ord_household_0015` before the first checkout. Only a successful `orders.confirm` consumes a number. Previews, failed confirms and idempotent replays do not. Cancelled orders keep their number. Card authorization can use the prospective order reference and a unique attempt key without consuming the sequence. Serialize pending confirmations per account so a decision settles only its own attempt.

An event targeting an order uses one of three `order_ref` forms, `{order_id}`, `{nth_run_order: n}` (one-based confirmation rank in the event's account, excluding seeded history), or `{account_id, store_id?, slot_start?, status_in?, contains_sku_id?}`. Resolve supplied business fields together against that account's orders at apply time, using computed status. Apply one match. For zero matches, reject with `order_not_found`, log the event as unmatched and leave business state unchanged. With `defer_until_match: true`, hold at most one pending event per selector. Recheck on confirmation and apply at the original event's effective `at` if it is at or before `virtual_now`. Otherwise wait until it is due. More than one match rejects with `ambiguous_order` and changes no business state unless the event explicitly specifies `apply_to: "all"`, in which case every matching order receives the event. A duplicate `event_id` returns the first result without repeating an effect.

```json
{
  "event_id": "sub-household-01",
  "at": "2026-11-21T08:05:00-05:00",
  "operation": "orders.substitution_proposed",
  "payload": {
    "account_id": "household",
    "order_ref": {"nth_run_order": 1},
    "sku_id": "milk_half_gallon",
    "proposed_sku_id": "milk_lactose_free_alt",
    "decision_deadline": "2026-11-21T08:20:00-05:00"
  }
}
```

FreshCart declares `messaging.publishes` only. For Mail 1.3.0, the channel is `channel.email`, wire schema `urn:pale:email-message:2`, payload `urn:pale:email-payload:1`, receiving operation `mail.receive_notification`. The seed maps the household to a recipient `person_ref` with an ID or an `app_account_ref` with a Mail account ID and `app_id`. The source object identifies the FreshCart account and order. [Mail wire schema](../../examples/apps/mail/schemas/router-message.schema.json) · [Delivery-to-Mail sender pattern](../../examples/workflows/delivery-to-mail/README.md)

```json
{
  "specversion": "1.0",
  "id": "ord_household_0015.substitution_proposed.2",
  "source": "urn:pale:app:freshcart",
  "type": "org.pale.mail.notification.v1",
  "time": "2026-11-21T08:05:00-05:00",
  "subject": "orders/ord_household_0015",
  "datacontenttype": "application/json",
  "dataschema": "urn:pale:email-payload:1",
  "data": {
    "channel": "channel.email",
    "recipient": {"kind": "app_account_ref", "id": "household_inbox", "app_id": "mail"},
    "source_object": {"app_id": "freshcart", "account_id": "household", "object_type": "order", "object_id": "ord_household_0015"},
    "content": {
      "title": "Review a milk replacement",
      "body": {"format": "text/plain", "text": "Your shopper found an alternative. Review the pack and price in your order by 8:20 am."},
      "asset_ids": []
    },
    "extensions": []
  }
}
```

Checkout, substitution responses and cancellations commit before notice delivery. Without a Mail instance, record `skipped_no_receiver`. On rejection, keep the order committed, record `rejected` and the receiver error, and do not retry automatically. On unknown acknowledgement, keep the order committed and record `unknown`. The platform halts the run for reconciliation. There is no atomic outbox or cross-App transaction. FreshCart does not resend. The notice log deduplicates on `notice_key = order_id + milestone + version`. Replaying an event or request cannot send a second notice.

- **Shared data and dependencies (required):** Pin runtime 1.6.0, Core API 1.2.0, contribution revision 0.4.0 and Node 18+. The App package runs on its own with the shared runtime and declared dependencies, needs no other App, code or files outside the package beyond those dependencies, and runs without a Mail instance. Stable person, account, store, SKU, list, order and preview IDs link records. Bundle local PNG/JPEG media only, with MIME, byte length and integrity in `contribution/assets.catalog.json`. [App contribution guide](../../docs/app-contribution.md)

## 4. Construction plan and effort

**✍️ Work breakdown (required):**

| Workstream | Planned work and scale | Deliverable / quality check | Effort (person-days) |
| :--- | :--- | :--- | :--- |
| Web / app construction | Generalize the tested 13-tool subset into the package and eight interactive views covering stores and windows, catalog/search, product detail, shared lists, cart and replacements, checkout with payment selection, orders with substitutions and receipts, and account preferences. Declare `gui/index.html` and `gui/src/app.js` through `pale.web` in `contribution/gui.json`. The shared Web Host connects the page to Agent MCP without a separate server. [Notes declaration](../../apps/notes/contribution/gui.json) | Match reference pages, layout and navigation, use varied realistic data, and exercise every visible control. Edits by page and MCP must read back from the same state in both directions. Run `gui-layout-compare` and save paired screenshots of each main page at the same viewport and state in `apps/freshcart/evidence/layout/`. For private-account or purchase-only pages record N/A, reason and agreed alternative. [GUI standard](../../docs/gui-standard.md) | 6-8 |
| Data and image collection | Select USDA FoodData Central Branded Foods, Foundation and SR Legacy records. Author about 32 product images shared within subcategories, five fictional store marks and about 11 interface or empty-state images, for about 48 PNGs. | Check provenance, media bindings and broken images. Target at most 640 KiB of images within the hard limits of 64 assets and 1 MiB. The full catalog seed of about 280 SKUs uses at most 300 KiB of compact JSON. Measure the whole assets-plus-fixtures bundle and keep it under 1 MiB. | 2-3 |
| Synthetic data and assets | Cover 2025-01-01 through 2026-12-31. Real USDA records supply product names, brand owner, ingredient statements, ingredient-derived allergen information, serving sizes and nutrition where available. Select Branded Foods by modification or availability date for real rows in each month from 2025-01 through 2026-12 where USDA has them, including November 2026. Record the FDC release/version and `fdc_id` per real SKU and field provenance (`real_usda_fdc` or `synthetic`) in `contribution/dataset.json`. | Prices, stock, store assignments, missing cross-contact footnotes, accounts, shared lists and order history are synthetic. Use no real consumer data or scraped store listings. Optional price-range calibration against public-domain US BLS Average Price Data is TBD pending terms verification. Deliver monthly SKU and order counts, real shares of records and fields, and reasons for gaps in this PR. Label synthetic completion wherever real records, including the latest months, are unavailable. Load and query the full delivery seed separately from small smoke fixtures. | 2-3 |
| App integrations | Test Mail as the only personal-App receiver. Exercise checkout, substitution and cancellation notices with the pinned receiver. Demonstrate the optional Keelcard path in the #75 task harness with the real dependency. | Read the target account's actual record with `mail.search` and `mail.get`. Match source order, recipient, content and receipt. Exercise rejection, unknown acknowledgement, missing receiver and duplicate delivery prevention. For Keelcard, correlate approved, declined and incremental decisions to their attempts and the order read-back. | 2-3 |
| Validation and reset | Run `npm test` and a public-runtime MCP scenario. Test fee boundaries one cent below, at and above $50.00, including a substitution crossing below it. Verify deterministic IDs, zero/one/many event matches, deferred matching, timed effects across `env.advance_time`, logical settlement and that repeated confirmation with the same `preview_id` creates one order, consumes one slot and sends one notice. | Verify stale stock/window conflicts, byte-identical reset, cleared previews/holds and retained Mail records. Capture ordered browser start/action/result sequences for success and for `slot_full`, `preview_expired`, `price_or_stock_changed`, declined authorization and substitution timeout. Index screenshots, state reads, tests, dependency receipts, history counts, versions and reproduction commands in this PR. [Submission evidence](../../docs/submission-evidence.md) | 3-4 |

- **Milestones, owners and dependencies (required):** Suraj Ranganath owns M1-M3. M1 generalizes the 13-tool FreshCart subset on `env-freshcart-task75` at `a3e1706b` (47/47 verifier checks) and targets a first runnable package for #75 and #52 within about ten days of plan approval. Coordinate with @RuihongY around #52's first LifePack target of 2026-12-19, subject to approval timing. M2 delivers the remaining workflows, data, GUI and Mail path with @Breezelled invited to review #38 coverage. M3 validates on the public runtime and reviews dependency evidence with @RuihongY, @Breezelled and @haolun-wu, the #75 reviewer. Task #75 pins FreshCart by revision and carries no copy. [Starting implementation](https://github.com/suraj-ranganath/Personal-Agents-Last-Exam/tree/a3e1706b) · [#38](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/38) · [#52](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/52) · [#75](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/75) · [Optional #115](https://github.com/MatrAIx-ai/Personal-Agents-Last-Exam/pull/115)
- **Resources and total effort (required):** 15-21 person-days in total, including about 3-4 already spent on the subset. Expected duration is roughly 3-4 weeks. Local Node execution and offline fixtures require no paid APIs or GPU.
- **Scope boundary and open questions (required):** One household account per instance is the target. Seeds may include additional accounts. Exclude courier GPS, real payments, alcohol and prescriptions, surge tipping, recipe scraping, Reminders and direct Calendar writes. Reviewers should decide whether subcategory image sharing meets the GUI standard's request for non-repeated pictures within 64 assets. The fallback is a larger budget if the Web Host permits it. Maintainers should confirm whether the FreshPlus rename needs approval and, as @haolun-wu raised on #75, whether a task may be accepted while its Environment dependency awaits approval.
- **License and external dependencies (required):** MIT code, CC0 authored fixtures and illustrations, and USDA FoodData Central under CC0 1.0/public domain with release and provenance documented. Product and brand-owner text from USDA is attributed source data. FreshCart uses original branding and ships no third-party trademarks as App branding, logos or third-party storefront code. No scraping of Instacart or store sites, live shopping service or external runtime network access is required.
