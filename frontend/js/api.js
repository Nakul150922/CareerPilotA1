/** Thin fetch wrapper that turns the API's error envelope into an Error with `.issues`. */

export class ApiError extends Error {
  constructor(message, { code, issues = [], status } = {}) {
    super(message);
    this.code = code;
    this.issues = issues;
    this.status = status;
  }
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError('Could not reach the server. Is the backend running?', { code: 'NETWORK' });
  }
  let body = null;
  try { body = await response.json(); } catch { /* non-JSON body */ }
  if (!response.ok) {
    const err = body && body.error;
    throw new ApiError(err ? err.message : `Request failed (${response.status}).`, {
      code: err ? err.code : 'HTTP_ERROR',
      issues: err && err.details && err.details.issues ? err.details.issues : [],
      status: response.status,
    });
  }
  return body;
}

export const api = {
  metadata: () => request('/api/metadata'),
  estimateSalary: (payload) => post('/api/salary/estimate', payload),
  calculateOffer: (payload) => post('/api/compensation/calculate', payload),
  compareOffers: (payload) => post('/api/compensation/compare', payload),
  coachAdvice: (payload) => post('/api/coach/advice', payload),
};

function post(path, payload) {
  return request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}
