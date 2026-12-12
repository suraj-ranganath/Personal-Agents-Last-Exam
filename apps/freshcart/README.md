# FreshCart

FreshCart is a synthetic grocery delivery App. It implements the shared list, checkout and shopper substitution workflows requested on Environment proposal #37 for task #75.

The `freshcart.` tools include `catalog.list`, `list.get`, `cart.get`, `cart.set` and `preview`. Preview shows list and cart totals in cents, the per-order delivery fee and tax, the live Keelcard per-transaction limit and the delivery slot. Shared-list events preserve who added each line and when.

Select a saved method with `payments.list` and `payments.select`, then use `checkout.place`. For Keelcard, each attempt records a request keyed by account, order and attempt number. Infra publishes it on `channel.card.authorization` using Keelcard's merchant contract (`urn:pale:card-authorization-message:1`) and applies the decision with `freshcart.checkout.decide`. Keelcard handles authorization and capture. Read declined attempts, reasons, spend-control pointers and abandoned payment selections with `checkout.attempts`.

Use `substitutions.list` and `substitutions.respond` for shopper offers. An increase on a Keelcard order requires a separate approval for the difference on that order. Read back the confirmation and subsequent adjustments with `orders.list` and `orders.get`.

See `fixtures/minimal.json` for a complete seed. Supply the account, owner and billing ZIP, catalog prices, saved payment methods, card limit, list and cart lines, delivery fee and tax, and one slot with an ID, delivery date and offset-qualified cutoff the preceding day. The seed also holds the selected method, serial counter, list total, order history, attempts, selections and substitutions. The binding identifies the owner and account. The reviewer GUI renders records from App state.
