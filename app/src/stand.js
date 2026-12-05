// Клиент стенда Мотива: вход (по образцу S-02), профиль, база знаний, действия с услугами.
// Адрес стенда и доступ команды задаются при сборке (см. .env.example):
//   REACT_APP_STAND_URL, REACT_APP_CLIENT_ID, REACT_APP_CLIENT_SECRET
// Токен абонента можно передать в адресе, как в WebView приложения: ?token=<access_token>

// Пустая строка — стенд на том же адресе, что и приложение (демо-сборка на стенде: /app/).
const RAW_URL = process.env.REACT_APP_STAND_URL;
export const STAND_URL = (RAW_URL === undefined ? 'http://localhost:8080' : RAW_URL).replace(/\/$/, '');
const CLIENT_ID = process.env.REACT_APP_CLIENT_ID || 'demo';
const CLIENT_SECRET = process.env.REACT_APP_CLIENT_SECRET || 'demo';
const KEY = 'motiv_stand_session';

// Ошибка стенда: { status, code, message } — тексты можно показывать абоненту.
export class StandError extends Error {
  constructor(status, body) {
    super((body && body.message) || `Ошибка стенда (${status})`);
    this.status = status;
    this.code = body && body.code;
    this.body = body || {};
  }
}

let session = load();
let sessionLifetime = new AbortController();
let refreshRequest = null;
const serviceQueries = new WeakMap();

function load() {
  try {
    const urlToken = new URLSearchParams(window.location.search).get('token');
    if (urlToken) return { access_token: urlToken, refresh_token: null, msisdn: msisdnFromJwt(urlToken), fromUrl: true };
    const raw = window.sessionStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (e) {
    return null;
  }
}

function save(s) {
  session = s;
  try {
    if (s && !s.fromUrl) window.sessionStorage.setItem(KEY, JSON.stringify(s));
    else if (!s) window.sessionStorage.removeItem(KEY);
  } catch (e) { /* хранилище недоступно — живём в памяти */ }
}

function replaceSession(next) {
  sessionLifetime.abort();
  sessionLifetime = new AbortController();
  refreshRequest = null;
  save(next);
}

function assertActive(signal) {
  if (signal.aborted) throw new DOMException('Сессия абонента завершена', 'AbortError');
}

function msisdnFromJwt(t) {
  try {
    const p = JSON.parse(decodeURIComponent(escape(atob(t.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))));
    return p.subscriber_number;
  } catch (e) {
    return null;
  }
}

export const getSession = () => session;
export const getToken = () => (session ? session.access_token : null);
export const getSessionSignal = () => sessionLifetime.signal;

async function tokenRequest(params, signal) {
  const r = await fetch(`${STAND_URL}/oauth/token`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
      Authorization: 'Basic ' + btoa(`${CLIENT_ID}:${CLIENT_SECRET}`),
    },
    body: new URLSearchParams(params).toString(),
    signal,
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new StandError(r.status, body);
  return body;
}

export async function login(msisdn, password) {
  const signal = getSessionSignal();
  const t = await tokenRequest({ grant_type: 'password', username: msisdn, password }, signal);
  assertActive(signal);
  replaceSession({ access_token: t.access_token, refresh_token: t.refresh_token, msisdn: msisdnFromJwt(t.access_token) });
  return session;
}

export function logout() {
  replaceSession(null);
  if (new URLSearchParams(window.location.search).get('token')) window.location.search = '';
}

async function refresh(signal, usedToken) {
  assertActive(signal);
  if (session?.access_token !== usedToken) return;
  if (!session || !session.refresh_token) throw new StandError(401, { message: 'Сессия истекла, войдите заново' });
  if (!refreshRequest) {
    refreshRequest = tokenRequest({ grant_type: 'refresh_token', refresh_token: session.refresh_token }, signal)
      .then((t) => {
        assertActive(signal);
        save({ ...session, access_token: t.access_token, refresh_token: t.refresh_token });
      })
      .finally(() => { if (!signal.aborted) refreshRequest = null; });
  }
  await refreshRequest;
}

async function call(path, { method = 'GET', body, query } = {}, signal = getSessionSignal(), retried = false) {
  assertActive(signal);
  if (!session) throw new StandError(401, { message: 'Нужно войти' });
  const usedToken = session.access_token;
  const qs = query ? '?' + new URLSearchParams(query).toString() : '';
  const r = await fetch(`${STAND_URL}${path}${qs}`, {
    method,
    headers: { Authorization: `Bearer ${usedToken}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  const data = await r.json().catch(() => ({}));
  assertActive(signal);
  if (r.status === 401 && data.code === 10121 && !retried) {
    await refresh(signal, usedToken);
    return call(path, { method, body, query }, signal, true);
  }
  if (!r.ok) throw new StandError(r.status, data);
  return data;
}

// --- методы стенда ---
export const getProfile = () => call('/profile');
export const searchKb = (q, limit = 5) => call('/kb/search', { query: { q, limit } });
export async function checkService(serviceId, action) {
  const signal = getSessionSignal();
  const result = await call('/services/check', { method: 'POST', body: { service_id: serviceId, action } }, signal);
  assertActive(signal);
  if (typeof result.query_id !== 'string' || !result.query_id) {
    throw new StandError(502, { message: 'Стенд не вернул идентификатор подтверждения.' });
  }
  if (!serviceQueries.has(signal)) serviceQueries.set(signal, new Set());
  serviceQueries.get(signal).add(result.query_id);
  return result;
}

export async function confirmService(queryId, code) {
  const signal = getSessionSignal();
  const queries = serviceQueries.get(signal);
  if (!queries?.has(queryId)) {
    throw new StandError(409, { message: 'Запрос не относится к текущему входу. Запросите новый SMS-код.' });
  }
  const result = await call('/services/confirm', { method: 'POST', body: { query_id: queryId, verify_code: code } }, signal);
  queries.delete(queryId);
  return result;
}
export const handoff = (payload) => call('/handoff', { method: 'POST', body: payload });
export const resetSubscriber = () => call('/reset', { method: 'POST' });
// Ссылка на пополнение на нужную сумму. Платит человек на странице оплаты, не агент.
export const createPaymentLink = (amount) => call('/payment/link', { method: 'POST', body: { amount } });

// Ссылки на оплату открываются с токеном абонента во фрагменте (как «телефон абонента»): приложение добавляет его само,
// поэтому агенту токен в ссылку вставлять не нужно.
export function withToken(url) {
  try {
    const base = STAND_URL || window.location.origin;
    const u = new URL(url, base);
    if (u.origin === new URL(base, window.location.origin).origin && u.pathname.startsWith('/pay/') && !u.hash) {
      u.hash = `token=${encodeURIComponent(getToken() || '')}`;
    }
    return u.toString();
  } catch (e) {
    return url;
  }
}

// «Телефон абонента» со входящими SMS — открывается человеком в отдельном окне.
export const phoneUrl = () => `${STAND_URL}/phone#token=${encodeURIComponent(getToken() || '')}`;
