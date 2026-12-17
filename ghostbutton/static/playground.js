'use strict';
const el = id => document.getElementById(id);
el('client').addEventListener('click', () => {
  el('client-result').textContent = 'Your account has three projects.';
});
async function request(path, result) {
  const target = el(result);
  target.textContent = 'Loading…';
  try {
    const response = await fetch(path, {cache: 'no-store'});
    target.textContent = response.ok ? 'Account loaded successfully.' : 'Request failed: HTTP ' + response.status;
  } catch (error) {
    target.textContent = 'Request failed: ' + error.message;
  }
}
el('api-success').addEventListener('click', () => request('/playground/api/success', 'success-result'));
el('api-failure').addEventListener('click', () => request('/playground/api/failure', 'failure-result'));
el('modal').addEventListener('click', () => el('settings').showModal());
el('close-modal').addEventListener('click', () => el('settings').close());
el('runtime').addEventListener('click', () => { throw new Error('Playground calculation failed'); });
el('loading').addEventListener('click', () => {
  const target = el('loading-result');
  target.setAttribute('aria-busy', 'true');
  target.textContent = 'Loading activity…';
});
