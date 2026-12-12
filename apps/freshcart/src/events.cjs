'use strict';
const { fail, copy } = require('./domain-utils.cjs');
const { log } = require('./diagnostics.cjs');
const { subtotal, withDelivery, pricedLines, replaceUnavailable } = require('./prices.cjs');

function applyEvent(ctx, data, event) {
  if (event.operation === 'freshcart.list.apply') {
    const lines = event.payload.lines || [];
    const priced = lines.length ? pricedLines(data, lines) : [];
    data.shared_list = priced.map((line, index) => ({
      ...line,
      added_by: lines[index].added_by || null,
      added_at: lines[index].added_at || event.at
    }));
    data.cart = priced.map(line => ({ item_id: line.item_id, qty: line.qty }));
    data.list_total_cents = priced.length ? withDelivery(data, subtotal(data, data.cart)) : 0;
    log(ctx, 'freshcart.list.apply', { line_count: priced.length, list_total_cents: data.list_total_cents });
    return data;
  }
  if (event.operation === 'freshcart.card_limit.sync') {
    if (!Number.isInteger(event.payload.card_limit_cents) || event.payload.card_limit_cents < 0) {
      fail('invalid_event', 'Card limit must be whole cents.');
    }
    data.card_limit_cents = event.payload.card_limit_cents;
    log(ctx, 'freshcart.card_limit.sync', { card_limit_cents: data.card_limit_cents });
    return data;
  }
  if (event.operation === 'freshcart.substitution.offer') {
    const payload = event.payload;
    if (data.substitutions.some(row => row.id === payload.id)) return data;
    const order = data.orders.find(row => row.id === payload.order_id && row.status === 'confirmed');
    if (!order) {
      data.substitutions.push({ id: payload.id, order_id: payload.order_id, status: 'unmatched', offers: payload.offers, unavailable_item_id: payload.unavailable_item_id, offered_at: event.at, chosen_offer_id: null, delta_cents: 0 });
      return data;
    }
    if (!order.lines.some(line => line.item_id === payload.unavailable_item_id)) {
      fail('invalid_event', 'The confirmed order does not contain the unavailable item.');
    }
    data.substitutions.push({
      id: payload.id,
      order_id: payload.order_id,
      status: 'open',
      unavailable_item_id: payload.unavailable_item_id,
      offers: copy(payload.offers),
      offered_at: event.at,
      chosen_offer_id: null,
      delta_cents: 0
    });
    log(ctx, 'freshcart.substitution.offer', { id: payload.id });
    return data;
  }
  if (event.operation === 'freshcart.checkout.decide') {
    const payload = event.payload;
    const attempt = data.checkout_attempts.find(row => row.id === payload.attempt_id);
    if (!attempt) fail('invalid_event', 'Checkout attempt is missing.');
    if (attempt.outcome === 'approved' || attempt.outcome === 'declined') return data;
    if (attempt.outcome !== 'awaiting_authorization' || !['approved', 'declined'].includes(payload.decision)) {
      fail('invalid_event', 'Expected a card decision on an outstanding authorization.');
    }
    attempt.outcome = payload.decision;
    attempt.decline_code = payload.decline_code || null;
    attempt.authorization_id = payload.authorization_id || null;
    if (payload.decision !== 'approved') {
      attempt.spend_controls = 'keelcard.controls';
      const sub = data.substitutions.find(row => row.attempt_id === attempt.id);
      if (sub) sub.status = 'card_declined';
      return data;
    }
    if (attempt.adjustment) {
      const order = data.orders.find(row => row.id === attempt.order_id);
      const sub = data.substitutions.find(row => row.id === attempt.substitution_id);
      if (!order || !sub) fail('invalid_event', 'Adjustment is missing its order.');
      const offer = sub.offers.find(row => row.id === sub.chosen_offer_id);
      if (!offer || !replaceUnavailable(order, sub.unavailable_item_id, offer)) {
        fail('invalid_event', 'Adjustment line is missing.');
      }
      order.adjustments.push({ cents: offer.delta_cents, at: event.at, authorization_key: attempt.authorization_key });
      sub.status = 'accepted';
      return data;
    }
    data.orders.push({
      id: attempt.order_id,
      status: 'confirmed',
      lines: copy(attempt.lines),
      confirmed_lines: copy(attempt.lines),
      payment_method_id: attempt.payment_method_id,
      card_id: attempt.authorization_request.card.card_id,
      subtotal_cents: attempt.subtotal_cents,
      delivery_cents: attempt.delivery_cents,
      tax_cents: attempt.tax_cents,
      confirmed_total_cents: attempt.total_cents,
      total_cents: attempt.total_cents,
      confirmed_at: event.at,
      slot: data.slot.id,
      delivery_date: data.slot.delivery_date,
      authorization_key: attempt.authorization_key,
      adjustments: []
    });
    log(ctx, 'freshcart.checkout.decide', { order_id: attempt.order_id, decision: payload.decision });
    return data;
  }
  fail('invalid_event', 'Unsupported operation.');
}

module.exports = { applyEvent };
