import http from 'k6/http';
import { check } from 'k6';
import { base, body, fixtures, params, runId, submit, summary } from './common.js';

export const options = { vus: 1, iterations: 1, thresholds: { checks: ['rate==1'] } };
export const handleSummary = summary;

export default function () {
  const input = { ...fixtures[0], id: `${runId}-gate` };
  check(http.get(`${base}/health`), { 'ready with database': (r) => r.status === 200 && body(r).status === 'ready' });
  check(submit({ id: 'bad id', taxYear: 2026, refundCents: -1 }), {
    'invalid input rejected': (r) => r.status === 400 && Object.keys(body(r).errors || {}).length === 3,
  });
  check(http.post(`${base}/returns`, '{', params), { 'malformed JSON rejected': (r) => r.status === 400 });
  check(submit(input), {
    'created with receipt': (r) => r.status === 201 && r.headers.Location === `/returns/${input.id}` &&
      body(r).id === input.id && body(r).refundCents === input.refundCents,
  });
  check(submit(input), { 'identical retry accepted': (r) => r.status === 200 && body(r).id === input.id });
  check(submit({ ...input, refundCents: 5 }), { 'conflicting retry rejected': (r) => r.status === 409 });
  check(http.get(`${base}/returns/${input.id}`), {
    'receipt correlates with unchanged stored return': (r) => r.status === 200 &&
      body(r).id === input.id && body(r).taxYear === input.taxYear &&
      body(r).refundCents === input.refundCents && body(r).status === 'Received',
  });
  check(http.get(`${base}/refunds/${input.id}`), {
    'new refund pending': (r) => r.status === 200 && body(r).status === 'Pending review',
  });
  check(http.get(`${base}/refunds/${fixtures[0].id}`), {
    'seed refund issued': (r) => r.status === 200 && body(r).status === 'Issued',
  });
  for (const route of ['returns', 'refunds', 'refund-status']) {
    check(http.get(`${base}/${route}/missing`), { [`${route} missing record`]: (r) => r.status === 404 });
  }
  check(http.get(`${base}/refund-status/${fixtures[0].id}`), {
    'status page reflects stored refund': (r) => r.status === 200 && r.body.includes('id="refund-state">Issued'),
  });
}
