import http from 'k6/http';
import { SharedArray } from 'k6/data';

export const base = __ENV.BASE_URL || 'http://127.0.0.1:5087';
export const runId = __ENV.RUN_ID || 'adhoc';
export const fixtures = new SharedArray('filers', () =>
  open('./filers.csv').trim().split('\n').slice(1).map((line) => {
    const [id, year, cents] = line.split(',');
    return { id, taxYear: Number(year), refundCents: Number(cents) };
  })
);
export const params = { headers: { 'Content-Type': 'application/json' }, timeout: '3s', redirects: 0 };
export function submit(input, tags = {}) {
  return http.post(`${base}/returns`, JSON.stringify(input), { ...params, tags });
}
export function body(response) {
  try { return response.json(); } catch (_) { return {}; }
}
export function summary(data) {
  const output = JSON.stringify(data, null, 2);
  return __ENV.SUMMARY ? { [__ENV.SUMMARY]: output } : { stdout: output };
}
