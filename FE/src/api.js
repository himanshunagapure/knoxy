// All backend calls live here, one function per endpoint.
const BASE = "/api/v1";

// ---------- auth state ----------
// The access token lives only in this module's memory. The refresh token is an
// HttpOnly cookie that JavaScript cannot read.
let accessToken = null;
let refreshing = null;
let onSessionExpired = () => {};

export const setSessionExpiredHandler = (fn) => { onSessionExpired = fn; };

// Remove tokens left behind by the previous localStorage implementation.
localStorage.removeItem("knoxy_session");

// Tell other tabs about login/logout so they re-read the session.
const channel = "BroadcastChannel" in window ? new BroadcastChannel("knoxy-auth") : null;
if (channel) channel.onmessage = () => window.location.reload();

// One auth call at a time across all tabs. Refresh tokens are single-use, so two
// parallel refreshes would look like token theft and revoke the whole session.
const withAuthLock = (fn) =>
  navigator.locks ? navigator.locks.request("knoxy-auth", fn) : fn();

const toError = (status, data) => {
  let msg = data?.detail ?? `Request failed (${status})`;
  if (Array.isArray(msg)) msg = msg.map((e) => e.msg).join(", "); // FastAPI validation errors
  const err = new Error(msg);
  err.status = status;
  return err;
};

// true = new access token, false = session is over.
// Throws on temporary problems (network, 503) so the user is not logged out.
function refreshAccessToken() {
  refreshing ??= withAuthLock(async () => {
    const res = await fetch(BASE + "/auth/refresh", { method: "POST", credentials: "same-origin" });
    if (res.status === 401) {
      accessToken = null;
      return false;
    }
    const data = await res.json().catch(() => null);
    if (!res.ok) throw toError(res.status, data);
    accessToken = data.access_token;
    return true;
  }).finally(() => { refreshing = null; });
  return refreshing;
}

// ---------- core request helper ----------
async function request(path, { method = "GET", body, form, headers = {}, auth = true } = {}, retry = true) {
  const sentToken = accessToken;
  const h = { ...headers };
  if (auth && sentToken) h.Authorization = `Bearer ${sentToken}`;
  if (body) h["Content-Type"] = "application/json";

  const res = await fetch(BASE + path, {
    method,
    headers: h,
    credentials: "same-origin",
    body: form ? form : body ? JSON.stringify(body) : undefined,
  });

  // Access token expired -> refresh once, then repeat the request.
  if (res.status === 401 && auth && retry) {
    // Skip the refresh if another request already got a newer token.
    const ok = accessToken !== sentToken || (await refreshAccessToken());
    if (ok) return request(path, { method, body, form, headers, auth }, false);
    onSessionExpired();
  }

  if (res.status === 204) return null;

  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }

  if (!res.ok) throw toError(res.status, data);
  return data;
}

const qs = (obj) => {
  const p = new URLSearchParams();
  Object.entries(obj).forEach(([k, v]) => v !== "" && v != null && p.append(k, v));
  return p.toString();
};

// ---------- Health ----------
export const getHealth = () => request("/health", { auth: false });
export const getReady = async () => {
  // /ready returns 503 with a useful body when something is down, so read it directly.
  const res = await fetch(BASE + "/ready");
  return res.json();
};
export const getQdrant = async () => {
  const res = await fetch(BASE + "/qdrant");
  return res.json();
};

// ---------- Auth ----------
export const register = (email, password) =>
  request("/auth/register", { method: "POST", body: { email, password }, auth: false });
export const login = (email, password) =>
  withAuthLock(async () => {
    const data = await request("/auth/login", { method: "POST", body: { email, password }, auth: false });
    accessToken = data.access_token;
    channel?.postMessage("login");
    return data.user;
  });
export const logout = () =>
  withAuthLock(async () => {
    await request("/auth/logout", { method: "POST", auth: false });
    accessToken = null;
    channel?.postMessage("logout");
  });
// On page load: returns the user, or null when there is no valid session.
export const restoreSession = async () =>
  (await refreshAccessToken()) ? getMe() : null;
export const getMe = () => request("/auth/me");

// ---------- Organizations & members ----------
export const createOrg = (name) => request("/orgs", { method: "POST", body: { name } });
export const listMembers = (orgId) => request(`/orgs/${orgId}/members`);
export const listOrgs = () => request("/orgs");
export const addMember = (orgId, email, role) =>
  request(`/orgs/${orgId}/members`, { method: "POST", body: { email, role } });
export const changeRole = (orgId, userId, role) =>
  request(`/orgs/${orgId}/members/${userId}`, { method: "PATCH", body: { role } });
export const removeMember = (orgId, userId) =>
  request(`/orgs/${orgId}/members/${userId}`, { method: "DELETE" });

// ---------- Documents ----------
export const uploadDocument = (orgId, file, title) => {
  const form = new FormData();
  form.append("file", file);
  if (title) form.append("title", title);
  return request(`/orgs/${orgId}/documents`, {
    method: "POST",
    form,
    headers: { "Idempotency-Key": crypto.randomUUID() },
  });
};
export const listDocuments = (orgId, params) => request(`/orgs/${orgId}/documents?${qs(params)}`);
export const listDocumentsCursor = (orgId, params) =>
  request(`/orgs/${orgId}/documents/cursor?${qs(params)}`);
export const getDocument = (orgId, docId) => request(`/orgs/${orgId}/documents/${docId}`);
export const renameDocument = (orgId, docId, title) =>
  request(`/orgs/${orgId}/documents/${docId}`, { method: "PATCH", body: { title } });
export const deleteDocument = (orgId, docId) =>
  request(`/orgs/${orgId}/documents/${docId}`, { method: "DELETE" });

// ---------- Versions ----------
export const listVersions = (orgId, docId) => request(`/orgs/${orgId}/documents/${docId}/versions`);
export const createVersion = (orgId, docId, storage_path, size_bytes) =>
  request(`/orgs/${orgId}/documents/${docId}/versions`, {
    method: "POST",
    body: { storage_path, size_bytes },
  });

// ---------- Tags ----------
export const listTags = (orgId) => request(`/orgs/${orgId}/tags`);
export const createTag = (orgId, name) => request(`/orgs/${orgId}/tags`, { method: "POST", body: { name } });
export const listDocTags = (orgId, docId) => request(`/orgs/${orgId}/documents/${docId}/tags`);
export const attachTag = (orgId, docId, tag_id) =>
  request(`/orgs/${orgId}/documents/${docId}/tags`, { method: "POST", body: { tag_id } });
export const detachTag = (orgId, docId, tagId) =>
  request(`/orgs/${orgId}/documents/${docId}/tags/${tagId}`, { method: "DELETE" });

// ---------- Search & Assistant ----------
export const searchDocs = (orgId, q, limit, offset) =>
  request(`/orgs/${orgId}/search?${qs({ q, limit, offset })}`);
export const askAssistant = (orgId, question, useGraph = true) =>
  request(`/orgs/${orgId}/assistant/ask`, { method: "POST", body: { question, use_graph: useGraph } });
