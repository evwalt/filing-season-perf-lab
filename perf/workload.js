import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { Rate } from 'k6/metrics';
import { base, body, fixtures, params, runId, submit, summary } from './common.js';

const mode = __ENV.MODE || 'load';
const target = Number(__ENV.TARGET_RATE || 120);
const profiles = {
  smoke: [[8, 8]],
  ci: [[40, 15]],
  load: [[target, 45]],
  soak: [[target, 180]],
  spike: [[target, 15], [target * 5, 15], [target, 25]],
  step: [[60, 20], [120, 20], [240, 20], [480, 20], [960, 20]],
  stress: [[240, 18], [480, 18], [960, 18], [1440, 18], [1920, 18], [2400, 18]],
  probe: [[Number(__ENV.RATE || 480), Number(__ENV.SECONDS || 25)]],
};

const stages = profiles[mode];
if (!stages || stages.some(([rate, seconds]) =>
  !Number.isInteger(rate) || rate < 1 || !Number.isInteger(seconds) || seconds < 1)) {
  throw new Error('Choose a known workload with positive integer rates and durations.');
}

const success = new Rate('business_success');
const scenarios = {};
const thresholds = {
  checks: ['rate>=0.99'],
  business_success: ['rate>=0.99'],
  http_req_failed: ['rate<=0.01'],
  http_req_duration: ['p(95)<=250'],
  dropped_iterations: ['count==0'],
};
let start = 0;
stages.forEach(([rate, seconds], i) => {
  const name = `s${i + 1}_r${rate}`;
  scenarios[name] = {
    executor: 'constant-arrival-rate',
    rate,
    timeUnit: '1s',
    duration: `${seconds}s`,
    startTime: `${start}s`,
    preAllocatedVUs: Math.max(8, Math.ceil(rate / 8)),
    maxVUs: Math.max(16, Math.ceil(rate / 4)),
    gracefulStop: '4s',
  };
  start += seconds;
  thresholds[`http_req_duration{scenario:${name}}`] = ['p(95)<=250'];
  thresholds[`business_success{scenario:${name}}`] = ['rate>=0.99'];
  thresholds[`http_reqs{scenario:${name}}`] = [`count>=${Math.ceil(rate * seconds * 0.99)}`];
  thresholds[`dropped_iterations{scenario:${name}}`] = ['count==0'];
});
for (const route of ['submit', 'return', 'refund']) {
  thresholds[`http_req_duration{operation:${route}}`] = ['p(95)<=250'];
}
export const options = { scenarios, thresholds, discardResponseBodies: false };
export function handleSummary(data) {
  return summary({ ...data, workload: { mode, stages } });
}

export default function () {
  const i = exec.scenario.iterationInTest;
  const fixture = fixtures[i % fixtures.length];
  let valid;
  if (i % 20 < 7) {
    const id = `${runId}-${exec.scenario.name.replace('_', '-')}-${i}`;
    const input = { ...fixture, id };
    const r = submit(input, { operation: 'submit' });
    if (r.status === 201) {
      console.log(`ACCEPTED,${id},${input.taxYear},${input.refundCents}`);
    }
    const result = body(r);
    valid = r.status === 201 && result.id === id && result.taxYear === input.taxYear &&
      result.refundCents === input.refundCents && result.status === 'Received';
  } else if (i % 20 < 11) {
    const r = http.get(`${base}/returns/${fixture.id}`, { ...params, tags: { operation: 'return' } });
    const result = body(r);
    valid = r.status === 200 && result.id === fixture.id && result.taxYear === fixture.taxYear &&
      result.refundCents === fixture.refundCents && result.status === 'Processed';
  } else {
    const r = http.get(`${base}/refunds/${fixture.id}`, { ...params, tags: { operation: 'refund' } });
    const result = body(r);
    valid = r.status === 200 && result.id === fixture.id && result.refundCents === fixture.refundCents &&
      result.status === (fixture.refundCents === 0 ? 'No refund due' : 'Issued');
  }
  check(valid, { 'correct response': (ok) => ok });
  success.add(valid);
}
