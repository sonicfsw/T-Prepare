const API_BASE_URL = import.meta.env?.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";
const BACKEND_BASE_URL = API_BASE_URL.replace(/\/api\/?$/, "");
const SESSION_KEY = "tprepare.session";

const readSession = () => {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY));
  } catch {
    return null;
  }
};

const writeSession = (session) => {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  window.dispatchEvent(new Event("tprepare-session-changed"));
};

const clearSession = () => {
  localStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event("tprepare-session-changed"));
};

const request = async (path, options = {}) => {
  const session = readSession();
  const headers = new Headers(options.headers || {});

  if (!(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (session?.token) {
    headers.set("Authorization", `Bearer ${session.token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  let data = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }

  if (!response.ok) {
    if (response.status === 401) {
      clearSession();
    }
    throw new Error(data.message || "Ошибка выполнения запроса.");
  }

  return data;
};

const normalizeSubject = (subject) => ({
  ...subject,
  id: subject.id || subject._id,
  ownerId: subject.ownerId || subject.owner_id,
  creationDate:
    subject.creationDate ||
    (subject.created_at ? new Date(subject.created_at).toLocaleDateString("ru-RU") : ""),
});

const normalizeTest = (test) => ({
  ...test,
  id: test.id || test._id,
});

const normalizeUser = (user) => ({
  ...user,
  id: user.id || user._id,
  createdAt: user.createdAt || user.created_at,
  updatedAt: user.updatedAt || user.updated_at,
  isActive: user.isActive ?? user.is_active,
});

const normalizeResult = (result) => ({
  ...result,
  id: result.id || result._id,
  ownerId: result.ownerId || result.owner_id,
  testId: result.testId || result.test_id,
  subjectId: result.subjectId || result.subject_id,
  subjectName: result.subjectName || result.subject_name,
  correctCount: result.correctCount ?? result.correct_count,
  createdAt: result.createdAt || result.created_at,
});

export const getSession = () => readSession();

export const isAuthenticated = () => Boolean(readSession()?.token);

export const registerUser = async ({ username, email, password }) => {
  const data = await request("/auth/register/", {
    method: "POST",
    body: JSON.stringify({ username, email, password }),
  });
  return data.user;
};

export const loginUser = async ({ email, password }) => {
  const data = await request("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  writeSession({ ...data.user, userId: data.user.id, token: data.token });
  return getSession();
};

export const startGoogleLogin = () => {
  window.location.href = `${BACKEND_BASE_URL}/accounts/google/login/?process=login`;
};

export const completeSocialLogin = async () => {
  const response = await fetch(`${API_BASE_URL}/auth/social/session/`, {
    credentials: "include",
  });
  let data = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }
  if (!response.ok) {
    throw new Error(data.message || "Не удалось завершить вход через Google.");
  }
  writeSession({ ...data.user, userId: data.user.id, token: data.token });
  return getSession();
};

export const logoutUser = async () => {
  try {
    await request("/auth/logout/", { method: "POST" });
  } finally {
    clearSession();
  }
};

export const updateProfile = async ({ username, email }) => {
  const data = await request("/auth/profile/", {
    method: "PUT",
    body: JSON.stringify({ username, email }),
  });
  const session = readSession();
  if (session) {
    writeSession({ ...session, ...data.user, userId: data.user.id });
  }
  return normalizeUser(data.user);
};

export const changePassword = async ({ currentPassword, newPassword }) =>
  request("/auth/change-password/", {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });

export const audit = async (event, details = {}) => {
  console.info("[audit]", event, details);
};

export const getAuditRecords = async () => {
  const data = await request("/audit/");
  return data.audit || [];
};

export const normalizeQuestions = (payload) => {
  const items = Array.isArray(payload) ? payload : payload?.questions || payload?.items || [];
  return items
    .map((item, index) => {
      const correct =
        item.correct_answer ||
        item.correctAnswer ||
        item.answer ||
        item.answers?.[0] ||
        "";
      const wrong =
        item.wrong_answers ||
        item.wrongAnswers ||
        item.options?.filter((option) => option !== correct) ||
        [];
      return {
        id: item.id || `q-${index + 1}`,
        question: String(item.question || item.title || `Вопрос ${index + 1}`).trim(),
        correct_answer: String(correct).trim(),
        wrong_answers: wrong.map((answer) => String(answer).trim()).filter(Boolean).slice(0, 3),
        tags: item.tags || [],
      };
    })
    .filter((item) => item.question && item.correct_answer);
};

export const questionsFromPlainText = (text) =>
  text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line, index) => ({
      id: `q-${index + 1}`,
      question: line.replace(/^\d+[\).:-]\s*/, ""),
      correct_answer: "Правильный ответ нужно заполнить при редактировании.",
      wrong_answers: ["Вариант 1", "Вариант 2", "Вариант 3"],
      tags: [],
    }));

export const getSubjects = async () => {
  const data = await request("/subjects/");
  return (data.subjects || []).map(normalizeSubject);
};

export const saveSubject = async ({ name, sourceFileName, sourceType, questions, file }) => {
  if (file) {
    const formData = new FormData();
    formData.append("name", name);
    formData.append("file", file, file.name);
    const data = await request("/subjects/", {
      method: "POST",
      body: formData,
    });
    return normalizeSubject(data.subject);
  }

  const data = await request("/subjects/", {
    method: "POST",
    body: JSON.stringify({
      name,
      source_file_name: sourceFileName,
      source_type: sourceType,
      questions,
    }),
  });
  return normalizeSubject(data.subject);
};

export const deleteSubject = async (subjectId) => {
  await request(`/subjects/${subjectId}/`, { method: "DELETE" });
};

export const updateSubject = async ({ subjectId, name, questions }) => {
  const data = await request(`/subjects/${subjectId}/`, {
    method: "PUT",
    body: JSON.stringify({ name, questions }),
  });
  return normalizeSubject(data.subject);
};

export const getSubject = async (subjectId) => {
  const data = await request(`/subjects/${subjectId}/`);
  return normalizeSubject(data.subject);
};

export const getSubjectStats = async (subjectId) => {
  const data = await request(`/subjects/${subjectId}/stats/`);
  return data.stats || {};
};

export const createTest = async (subjectId) => {
  const data = await request(`/subjects/${subjectId}/tests/`, { method: "POST" });
  return normalizeTest(data.test);
};

export const getTest = async (testId) => {
  const data = await request(`/tests/${testId}/`);
  return normalizeTest(data.test);
};

export const submitTest = async ({ testId, answers }) => {
  const data = await request(`/tests/${testId}/submit/`, {
    method: "POST",
    body: JSON.stringify({ answers }),
  });
  return data.result;
};

export const getResults = async () => {
  const data = await request("/results/");
  return (data.results || []).map(normalizeResult);
};

export const getResult = async (resultId) => {
  const data = await request(`/results/${resultId}/`);
  return normalizeResult(data.result);
};

export const getAdminOverview = async () => {
  const data = await request("/admin/overview/");
  return {
    stats: data.stats || {},
    subjects: (data.subjects || []).map(normalizeSubject),
    results: (data.results || []).map(normalizeResult),
  };
};

export const getAdminUsers = async () => {
  const data = await request("/admin/users/");
  return (data.users || []).map(normalizeUser);
};

export const updateAdminUser = async ({ userId, role, isActive }) => {
  const body = {};
  if (role !== undefined) {
    body.role = role;
  }
  if (isActive !== undefined) {
    body.is_active = isActive;
  }
  const data = await request(`/admin/users/${userId}/`, {
    method: "PUT",
    body: JSON.stringify(body),
  });
  return normalizeUser(data.user);
};

export const createBackup = async () => request("/admin/backup/");
