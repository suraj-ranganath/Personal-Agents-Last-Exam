'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const app = require('../plugin.cjs');
const seed = require('../fixtures/minimal.json');
const binding = require('../fixtures/binding.json');

function shop() {
  const data = structuredClone(seed);
  const ctx = { app_id: 'freshcart', binding, virtual_now: '2027-04-01T12:00:00Z' };
  const tool = (name, args = {}) => app.handleTool(ctx, data, 'freshcart.' + name, args).result;
  const event = (name, payload) => app.applyEvent(ctx, data, { operation: 'freshcart.' + name, payload, at: ctx.virtual_now });
  app.validateSeed(ctx, data);
  event('list.apply', { lines: [{ item_id: 'item-sample', qty: 2, added_by: 'person-demo', added_at: ctx.virtual_now }] });
  return { ctx, data, tool, event };
}

test('preview, payment history and the exact cutoff come from the seed', () => {
  const { ctx, data, tool } = shop();
  const preview = tool('preview');
  assert.equal(preview.list_total_cents, 474);
  assert.equal(preview.cart_total_cents, 474);
  assert.equal(preview.tax_cents, 25);
  assert.equal(preview.card_limit_cents, 5000);
  assert.equal(tool('list.get').items[0].added_at, ctx.virtual_now);
  assert.equal(tool('list.get').items[0].added_by, 'person-demo');
  tool('payments.select', { payment_method_id: 'pm-demo' });
  tool('payments.select', { payment_method_id: 'pm-demo' });
  assert.equal(tool('checkout.attempts').payment_selections[0].abandoned, true);
  assert.throws(() => tool('checkout.place', { slot: 'evening' }), /Available delivery slot/);
  ctx.virtual_now = data.slot.cutoff_at;
  assert.throws(() => tool('checkout.place'), /Checkout is closed/);
  assert.equal(data.checkout_attempts.length, 0);
});

test('decline, retry and substitution use separate authorizations on one order', () => {
  const { ctx, data, tool, event } = shop();
  tool('payments.select', { payment_method_id: 'pm-demo' });
  const first = tool('checkout.place', { order_id: 'one' });
  assert.equal(first.authorization_key, 'freshcart:fc-demo:one:1');
  assert.throws(() => tool('checkout.place', { order_id: 'one' }), /already used/);
  const decline = { attempt_id: first.attempt_id, decision: 'declined', decline_code: 'exceeds_transaction_limit' };
  event('checkout.decide', decline);
  const attempt = tool('checkout.attempts').attempts[0];
  assert.equal(attempt.decline_code, decline.decline_code);
  assert.equal(attempt.spend_controls, 'keelcard.controls');
  assert.deepEqual(tool('orders.list').orders, []);

  const retry = tool('checkout.place', { order_id: 'one' });
  assert.equal(retry.authorization_key, 'freshcart:fc-demo:one:2');
  const decision = { attempt_id: retry.attempt_id, decision: 'approved', authorization_id: 'auth-2' };
  event('checkout.decide', decision);
  event('checkout.decide', decision);
  const order = () => tool('orders.get', { id: 'one' }).order;
  assert.equal(order().tax_cents, 25);
  assert.equal(order().card_id, 'card-demo');
  assert.equal(order().slot, data.slot.id);
  assert.equal(order().delivery_date, data.slot.delivery_date);

  event('substitution.offer', { id: 'sub', order_id: 'one', unavailable_item_id: 'item-sample',
    offers: [{ id: 'opt', item_id: 'replacement', label: 'Replacement oats', delta_cents: 40 }] });
  const sub = tool('substitutions.respond', { substitution_id: 'sub', offer_id: 'opt' });
  assert.equal(sub.authorization_key, 'freshcart:fc-demo:one:3');
  const request = data.checkout_attempts.at(-1).authorization_request;
  assert.equal(request.amount_cents, 40);
  assert.equal(request.card.card_id, 'card-demo');
  assert.equal(request.merchant_ref.object_id, 'one');
  assert.equal(order().total_cents, 474);
  event('checkout.decide', { attempt_id: sub.attempt_id, decision: 'approved', authorization_id: 'auth-3' });
  assert.equal(order().total_cents, 514);
  assert.equal(order().confirmed_total_cents, 474);
  assert.equal(tool('orders.list').orders.length, 1);
  app.validateSeed(ctx, data);
});
