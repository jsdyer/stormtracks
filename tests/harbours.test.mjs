import assert from 'node:assert/strict';
import test from 'node:test';
import {gaugeIndex, peakIndex} from '../web/harbours.mjs';

test('station peaks preserve unavailable periods, negative readings and the first tied peak', () => {
  assert.equal(peakIndex([null, null]), -1);
  assert.equal(peakIndex([null, -0.4, -0.2, null]), 2);
  assert.equal(peakIndex([null, 0, 0]), 1);
});

test('gauge links restore only exact quarter hours in the saved storm window', () => {
  const event = {start: '2022-09-23T00:00:00Z', stations: [{differences: [0, null, 0.25]}]};
  assert.equal(gaugeIndex(event, '2022-09-23T00:00:00Z'), 0);
  assert.equal(gaugeIndex(event, '2022-09-23T00:15:00Z'), 1);
  assert.equal(gaugeIndex(event, '2022-09-23T00:30:00Z'), 2);
  for (const invalid of [null, '', 'invalid', '2022-09-22T23:45:00Z', '2022-09-23T00:01:00Z',
    '2022-09-23T00:15:01Z', '2022-09-23T00:15:00', '2022-09-23T00:45:00Z']) {
    assert.equal(gaugeIndex(event, invalid), -1);
  }
});
