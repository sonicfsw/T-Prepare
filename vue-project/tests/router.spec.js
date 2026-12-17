import { it, expect, vi, beforeEach } from 'vitest';
vi.mock('vue-router', async original => {
  const actual = await original();
  return { ...actual, createWebHistory: actual.createMemoryHistory };
});
import router from '../src/router';
beforeEach(async () => { const data = new Map(); vi.stubGlobal('localStorage', { getItem: key => data.get(key) ?? null, setItem: (key, value) => data.set(key, value), removeItem: key => data.delete(key) }); await router.push('/'); });
it.each([
  [null, '/personalaccount', '/?auth=required'], [null, '/exam', '/?auth=required'],
  [null, '/admin', '/?auth=required'], ['student', '/admin', '/personalaccount'],
  ['student', '/exam', '/exam'], ['admin', '/admin', '/admin'], [null, '/contacts', '/contacts'],
])('route role=%s path=%s', async (role, path, expected) => {
  if (role) localStorage.setItem('tprepare.session', JSON.stringify({ token: 'test', role }));
  await router.push(path); expect(router.currentRoute.value.fullPath).toBe(expected);
});
