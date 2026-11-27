// @vitest-environment node
import assert from "node:assert/strict";
import { beforeEach, afterEach, it, vi } from "vitest";
afterEach(() => vi.restoreAllMocks());
const test = (name, run) => it(name, () => run({ mock: {
  method(object, key, implementation) {
    const spy = vi.spyOn(object, key).mockImplementation(implementation);
    return { mock: { restore: () => spy.mockRestore(), callCount: () => spy.mock.calls.length } };
  },
} }));
import * as api from "../src/services/security.js";

const sessionKey = "tprepare.session";
const user = { id: "u1", username: "Student", email: "student@example.com", role: "student" };
const block = { _id: "s1", owner_id: "u1", name: "Networks" };
const result = { _id: "r1", owner_id: "u1", subject_id: "s1", test_id: "t1", correct_count: 0, total: 2 };
let storage, events;

beforeEach(() => {
  storage = new Map();
  events = [];
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: {
      getItem: (key) => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
      removeItem: (key) => storage.delete(key),
    },
  });
  globalThis.window = { location: {}, dispatchEvent: (event) => events.push(event.type) };
});

function expectRequest(t, path, { method = "GET", payload, status = 200, check } = {}) {
  return t.mock.method(globalThis, "fetch", async (url, options = {}) => {
    assert.equal(new URL(url).pathname, "/api" + path);
    assert.equal(options.method ?? "GET", method);
    check?.(options);
    return Response.json(payload ?? {}, { status });
  });
}

function setSession() {
  storage.set(sessionKey, JSON.stringify({ ...user, token: "local-test-token" }));
}

test("normalization supports aliases, trims fields and rejects incomplete questions", () => {
  assert.deepEqual(api.normalizeQuestions({ items: [
    { title: " DNS? ", answers: [" DNS "], options: [" DNS ", " FTP ", "", "SMTP", "SSH", "EXTRA"] },
    { question: "Missing answer" },
    { question: " ", correctAnswer: "no" },
  ] }), [{
    id: "q-1", question: "DNS?", correct_answer: "DNS", wrong_answers: ["FTP", "SMTP", "SSH"], tags: [],
  }]);
  const [q] = api.normalizeQuestions([{ id: "custom", question: "HTTP?", answer: "HTTP", wrongAnswers: ["FTP"], tags: ["net"] }]);
  assert.equal(q.id, "custom");
  assert.deepEqual(q.tags, ["net"]);
  assert.deepEqual(q.wrong_answers, ["FTP"]);
  assert.deepEqual(api.normalizeQuestions(null), []);
  assert.deepEqual(api.questionsFromPlainText("1. DNS?\r\n\r\n2) HTTP?").map((q) => q.question), ["DNS?", "HTTP?"]);
});

test("login saves session and sends normalized bearer header on next request", async (t) => {
  const login = expectRequest(t, "/auth/login/", {
    method: "POST", payload: { user, token: "abc" },
    check: ({ body, headers }) => {
      assert.deepEqual(JSON.parse(body), { email: user.email, password: "Secret123" });
      assert.equal(headers.get("Content-Type"), "application/json");
      assert.equal(headers.has("Authorization"), false);
    },
  });
  storage.set(sessionKey, "{bad JSON");
  assert.equal(api.isAuthenticated(), false);
  assert.equal((await api.loginUser({ email: user.email, password: "Secret123" })).userId, "u1");
  assert.equal(api.isAuthenticated(), true);
  assert.deepEqual(events, ["tprepare-session-changed"]);
  login.mock.restore();
  expectRequest(t, "/subjects/", {
    payload: { subjects: [block] },
    check: ({ headers }) => assert.equal(headers.get("Authorization"), "Bearer abc"),
  });
  assert.equal((await api.getSubjects())[0].ownerId, "u1");
});

test("401 clears session while 403 retains it", async (t) => {
  setSession();
  const forbidden = expectRequest(t, "/admin/users/", { status: 403, payload: { message: "Forbidden" } });
  await assert.rejects(api.getAdminUsers(), /Forbidden/);
  assert.equal(api.isAuthenticated(), true);
  forbidden.mock.restore();
  expectRequest(t, "/subjects/", { status: 401, payload: { message: "Expired" } });
  await assert.rejects(api.getSubjects(), /Expired/);
  assert.equal(api.getSession(), null);
});

test("logout clears the browser session even when network fails", async (t) => {
  setSession();
  t.mock.method(globalThis, "fetch", async () => { throw new Error("offline"); });
  await assert.rejects(api.logoutUser(), /offline/);
  assert.equal(api.getSession(), null);
  assert.deepEqual(events, ["tprepare-session-changed"]);
});

test("Google session bridge sends cookies, stores token and handles malformed errors", async (t) => {
  api.startGoogleLogin();
  assert.equal(new URL(window.location.href).pathname, "/accounts/google/login/");
  assert.equal(new URL(window.location.href).searchParams.get("process"), "login");
  const fetch = expectRequest(t, "/auth/social/session/", {
    payload: { user, token: "oauth" }, check: (options) => assert.equal(options.credentials, "include"),
  });
  assert.equal((await api.completeSocialLogin()).token, "oauth");
  fetch.mock.restore();
  t.mock.method(globalThis, "fetch", async () => new Response("not JSON", { status: 502 }));
  await assert.rejects(api.completeSocialLogin(), /Google/);
  await assert.rejects(api.getSubjects(), /Ошибка выполнения запроса/);
});

test("file upload uses multipart and lets fetch set the boundary", async (t) => {
  setSession();
  expectRequest(t, "/subjects/", {
    method: "POST", payload: { subject: block },
    check: ({ body, headers }) => {
      assert.ok(body instanceof FormData);
      assert.equal(body.get("name"), "Networks");
      assert.equal(body.get("file").name, "questions.json");
      assert.equal(headers.has("Content-Type"), false);
    },
  });
  assert.equal((await api.saveSubject({ name: "Networks", file: new File(["[]"], "questions.json") })).id, "s1");
});

const checks = [
  ["/auth/register/", "POST", { user }, () => api.registerUser({ username: "Student", email: user.email, password: "Secret123" }), user],
  ["/auth/profile/", "PUT", { user: { ...user, username: "New" } }, () => api.updateProfile({ username: "New" }), { username: "New" }, { username: "New" }],
  ["/auth/change-password/", "POST", { status: "ok" }, () => api.changePassword({ currentPassword: "Old12345", newPassword: "New12345" }), { status: "ok" }, { current_password: "Old12345", new_password: "New12345" }],
  ["/subjects/", "POST", { subject: block }, () => api.saveSubject({ name: "Networks", sourceFileName: "manual", sourceType: "json", questions: [] }), { id: "s1" }, { name: "Networks", source_file_name: "manual", source_type: "json", questions: [] }],
  ["/subjects/s1/", "GET", { subject: block }, () => api.getSubject("s1"), { id: "s1" }],
  ["/subjects/s1/", "PUT", { subject: block }, () => api.updateSubject({ subjectId: "s1", name: "Networks", questions: [] }), { id: "s1" }, { name: "Networks", questions: [] }],
  ["/subjects/s1/", "DELETE", {}, () => api.deleteSubject("s1"), undefined],
  ["/subjects/s1/stats/", "GET", { stats: { attempts: 2 } }, () => api.getSubjectStats("s1"), { attempts: 2 }],
  ["/subjects/s1/tests/", "POST", { test: { _id: "t1" } }, () => api.createTest("s1"), { id: "t1" }],
  ["/tests/t1/", "GET", { test: { id: "t1" } }, () => api.getTest("t1"), { id: "t1" }],
  ["/tests/t1/submit/", "POST", { result }, () => api.submitTest({ testId: "t1", answers: { 0: "HTTP" } }), result, { answers: { 0: "HTTP" } }],
  ["/results/r1/", "GET", { result }, () => api.getResult("r1"), { id: "r1", correctCount: 0, subjectId: "s1" }],
  ["/admin/backup/", "GET", { users: [], audit: [] }, () => api.createBackup(), { users: [], audit: [] }],
  ["/admin/users/u1/", "PUT", { user: { ...user, is_active: false } }, () => api.updateAdminUser({ userId: "u1", isActive: false }), { isActive: false }, { is_active: false }],
];
for (const [path, method, payload, run, expected, body] of checks) {
  test(`${method} ${path} sends the expected request and returns usable data`, async (t) => {
    setSession();
    const fetch = expectRequest(t, path, {
      method, payload,
      check: (options) => { if (body !== undefined) assert.deepEqual(JSON.parse(options.body), body); },
    });
    const data = await run();
    assert.equal(fetch.mock.callCount(), 1);
    if (expected === undefined) assert.equal(data, undefined);
    else for (const [key, value] of Object.entries(expected)) assert.deepEqual(data[key], value);
    if (path === "/auth/profile/") {
      assert.equal(api.getSession().username, "New");
      assert.equal(api.getSession().token, "local-test-token");
    }
  });
}

test("admin overview, users, audit and result lists translate API collections", async (t) => {
  const routes = {
    "/api/admin/overview/": { stats: { users: 1 }, subjects: [block], results: [result] },
    "/api/admin/users/": { users: [{ _id: "u1", is_active: false }] },
    "/api/audit/": { audit: [{ event: "auth.login_success" }] },
    "/api/results/": { results: [result] },
  };
  t.mock.method(globalThis, "fetch", async (url) => Response.json(routes[new URL(url).pathname]));
  const overview = await api.getAdminOverview();
  assert.equal(overview.stats.users, 1);
  assert.equal(overview.subjects[0].id, "s1");
  assert.equal(overview.results[0].testId, "t1");
  assert.equal((await api.getAdminUsers())[0].isActive, false);
  assert.equal((await api.getAuditRecords())[0].event, "auth.login_success");
  assert.equal((await api.getResults())[0].correctCount, 0);
});

test('registration sends full payload and admin role is not dropped', async t => {
  const fetch = expectRequest(t, '/auth/register/', { method: 'POST', payload: { user }, check: ({ body }) => assert.deepEqual(JSON.parse(body), { username: 'Student', email: user.email, password: 'Secret123' }) });
  await api.registerUser({ username: 'Student', email: user.email, password: 'Secret123' }); fetch.mock.restore();
  expectRequest(t, '/admin/users/u1/', { method: 'PUT', payload: { user: { ...user, role: 'admin' } }, check: ({ body }) => assert.deepEqual(JSON.parse(body), { role: 'admin', is_active: false }) });
  assert.equal((await api.updateAdminUser({ userId: 'u1', role: 'admin', isActive: false })).role, 'admin');
});

test('list contracts use GET, empty responses fall back and OAuth errors propagate', async t => {
  for (const [path, call, payload] of [
    ['/subjects/', api.getSubjects, { subjects: [block] }], ['/results/', api.getResults, { results: [result] }],
    ['/admin/users/', api.getAdminUsers, { users: [user] }], ['/audit/', api.getAuditRecords, { audit: [] }],
    ['/admin/overview/', api.getAdminOverview, { stats: { users: 1 } }],
  ]) {
    const mock = expectRequest(t, path, { payload }); await call(); assert.equal(mock.mock.callCount(), 1); mock.mock.restore();
  }
  const mock = expectRequest(t, '/auth/social/session/', { status: 401, payload: { message: 'Cancelled' } });
  await assert.rejects(api.completeSocialLogin(), /Cancelled/); mock.mock.restore();
  t.mock.method(globalThis, 'fetch', async () => Response.json({}));
  for (const call of [api.getSubjects, api.getResults, api.getAdminUsers, api.getAuditRecords]) assert.deepEqual(await call(), []);
  assert.deepEqual(await api.getSubjectStats('s1'), {});
  assert.deepEqual(await api.getAdminOverview(), { stats: {}, subjects: [], results: [] });
});

test('questions object, blank and fallback fields retain current semantics', () => {
  assert.deepEqual(api.normalizeQuestions({ questions: [{ correctAnswer: ' a ', wrong_answers: [' a ', ' b ', ' b ', 'c'] }] }), [{ id: 'q-1', question: 'Вопрос 1', correct_answer: 'a', wrong_answers: ['a', 'b', 'b'], tags: [] }]);
  assert.deepEqual(api.normalizeQuestions({}), []);
  assert.deepEqual(api.questionsFromPlainText(' \n'), []);
});
