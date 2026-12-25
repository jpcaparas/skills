const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const { test } = require('node:test');

const entrypoint = path.join(__dirname, '..', 'src', 'dispatch.cjs');

function dispatch(body) {
  return spawnSync(process.execPath, [entrypoint, body], { encoding: 'utf8' });
}

test('booking produces the configured JSON label on stdout', () => {
  const result = dispatch('reference=WH-42&recipient=Maya');
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, '');
  assert.equal(
    result.stdout,
    '{"type":"dispatch-label","reference":"WH-42","recipient":"Maya"}\n',
  );
});

test('percent-encoded recipient names reach the printed label unchanged', () => {
  const result = dispatch('reference=WH-43&recipient=Jos%C3%A9%20Li');
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, '');
  assert.deepEqual(JSON.parse(result.stdout), {
    type: 'dispatch-label',
    reference: 'WH-43',
    recipient: 'José Li',
  });
});

test('form spaces and literal plus signs remain distinct on the label', () => {
  const result = dispatch('reference=WH-44&recipient=R%2BD+Receiving');
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, '');
  assert.deepEqual(JSON.parse(result.stdout), {
    type: 'dispatch-label',
    reference: 'WH-44',
    recipient: 'R+D Receiving',
  });
});

test('incomplete bookings fail without printing a partial label', () => {
  const result = dispatch('reference=WH-45');
  assert.equal(result.status, 1);
  assert.equal(result.stdout, '');
  assert.equal(result.stderr, 'Booking requires reference and recipient\n');
});
