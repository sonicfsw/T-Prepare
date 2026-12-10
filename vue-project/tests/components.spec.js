import { beforeEach, afterEach, describe, it, expect, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createRouter, createMemoryHistory } from 'vue-router';
import Upload from '../src/components/UploadPopUp.vue';
import Popup from '../src/components/PopUp.vue';
import Exam from '../src/pages/exam.vue';
import Account from '../src/pages/PersonalAccount.vue';
import OAuth from '../src/pages/OAuthCallback.vue';
import * as api from '../src/services/security';
vi.mock('../src/services/security', async (original) => ({
  ...await original(), audit: vi.fn(), createTest: vi.fn(), submitTest: vi.fn(),
  getSubjects: vi.fn(), getSession: vi.fn(), saveSubject: vi.fn(), updateSubject: vi.fn(),
  deleteSubject: vi.fn(), completeSocialLogin: vi.fn(),
}));
const questions = [{ id: 'q1', question: 'Protocol?', correct_answer: 'HTTP', wrong_answers: ['PNG', 'FTP', 'SSH'], options: ['HTTP', 'PNG', 'FTP', 'SSH'] }];
const block = { id: 's1', ownerId: 'u1', name: 'Network', questions };
let wrappers;
beforeEach(() => {
  vi.clearAllMocks(); wrappers = [];
  api.getSession.mockReturnValue({ role: 'student', userId: 'u1' });
  api.getSubjects.mockResolvedValue([structuredClone(block)]);
  api.createTest.mockResolvedValue({ id: 't1', subject_id: 's1', subject_name: 'Network', questions: structuredClone(questions) });
  api.submitTest.mockResolvedValue({ correct_count: 1 });
  vi.stubGlobal('alert', vi.fn());
});
afterEach(() => { wrappers.forEach(w => w.unmount()); vi.useRealTimers(); vi.unstubAllGlobals(); });
async function render(component, props = {}) {
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', name: 'home', component: { template: '<div />' } },
    { path: '/personalaccount', name: 'personalaccount', component: { template: '<div />' } },
    { path: '/exam', component: { template: '<div />' } },
  ] });
  await router.push('/exam?subjectId=s1'); await router.isReady();
  const wrapper = mount(component, { props, global: { plugins: [router] } });
  wrappers.push(wrapper); await flushPromises(); return { wrapper, router };
}
function button(w, text) { return w.findAll('button').find(b => b.text().includes(text)); }
async function chooseFile(w, name, content) {
  const input = w.get('input[type=file]');
  const file = new File([content], name);
  Object.defineProperty(input.element, 'files', { configurable: true, value: [file] });
  await input.trigger('change');
  if (/\.(pdf|docx?)$/i.test(name)) {
    await vi.waitFor(() => expect(w.vm.fileData).toBe(file));
    expect(w.get('.upload-popup__status').text()).toContain(name);
  } else {
    await vi.waitFor(() => expect(w.vm.jsonData || w.vm.errorMessage).toBeTruthy());
  }
  return file;
}
describe('upload UI', () => {
  it.each(['server', 'self-check'])('emits actual %s payload', async mode => {
    const { wrapper: w } = await render(Upload);
    await w.get('input[type=text]').setValue('Network');
    await chooseFile(w, 'Q.JSON', JSON.stringify(questions));
    await button(w, mode === 'server' ? 'QuizAI' : 'самопроверки').trigger('click');
    const args = w.emitted('add-subject')[0];
    expect(args.slice(0, 4)).toEqual(['Network', questions.map(({options, ...q}) => ({ ...q, tags: [] })), 'Q.JSON', mode]);
    expect(mode === 'server' ? args[4] instanceof File : args[4] === null).toBe(true);
    expect(w.emitted('close')).toHaveLength(1);
  });
  it.each(['test.pdf', 'test.doc', 'test.docx'])('selects and emits the actual document %s', async name => {
    const { wrapper: w } = await render(Upload);
    await w.get('input[type=text]').setValue('Network');
    const file = await chooseFile(w, name, 'test document');
    await button(w, 'QuizAI').trigger('click');
    expect(w.emitted('add-subject')).toEqual([['Network', null, name, 'server', file]]);
    expect(w.emitted('close')).toHaveLength(1);
  });
  it('handles missing inputs, TXT, malformed JSON and unsupported files', async () => {
    const { wrapper: w } = await render(Upload);
    await button(w, 'QuizAI').trigger('click'); expect(w.text()).toContain('Введите название');
    await button(w, 'самопроверки').trigger('click'); expect(w.text()).toContain('нужен JSON');
    await chooseFile(w, 'q.txt', '1. First\n\n2) Second');
    expect(w.vm.jsonData.map(q => q.question)).toEqual(['First', 'Second']);
    await chooseFile(w, 'q.json', '{'); expect(w.text()).toContain('не удалось разобрать');
    await chooseFile(w, 'q.exe', 'x'); expect(w.text()).toContain('Пожалуйста, загрузите');
    expect(w.emitted('add-subject')).toBeUndefined();
  });
});
describe('editor UI', () => {
  it('saves edited text and keeps original props and options intact', async () => {
    const { wrapper: w } = await render(Popup, { subjectId: 's1', subjectName: 'Network', questions });
    await button(w, 'Показать').trigger('click');
    await w.get('textarea').setValue('Changed');
    await button(w, 'Сохранить').trigger('click');
    expect(w.emitted('update-subject')[0][0]).toEqual({ id: 's1', name: 'Network', questions: [{ ...questions[0], question: 'Changed' }] });
    expect(questions[0].question).toBe('Protocol?');
  });
  it('closing discards local edits and starting test does not save them', async () => {
    const { wrapper: w, router } = await render(Popup, { subjectId: 's1', questions });
    await w.get('textarea').setValue('Unsaved');
    await w.get('.close-btn').trigger('click');
    expect(w.emitted('close')).toHaveLength(1);
    expect(w.emitted('update-subject')).toBeUndefined();
    await button(w, 'Создать тест').trigger('click'); await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe('/exam?subjectId=s1');
    expect(w.emitted('update-subject')).toBeUndefined();
    const reopened = await render(Popup, { subjectId: 's1', questions });
    expect(reopened.wrapper.get('textarea').element.value).toBe('Protocol?');
  });
  it('share opens a generic account link and closes', async () => {
    const { wrapper: w } = await render(Popup, { questions });
    await button(w, 'Поделиться').trigger('click');
    expect(w.get('.share-input').element.value).toBe(`${window.location.origin}/personalaccount`);
    expect(w.get('.share-input').attributes()).toHaveProperty('readonly');
    await w.get('.referal-popup .close-btn').trigger('click');
    expect(w.find('.referal-popup').exists()).toBe(false);
  });
});
describe('exam UI', () => {
  it('selects only one answer, submits and returns to account', async () => {
    const { wrapper: w, router } = await render(Exam);
    const radios = w.findAll('input[type=radio]');
    await radios[1].setValue(); await radios[0].setValue();
    expect(radios.filter(r => r.element.checked)).toHaveLength(1);
    await button(w, 'Проверить').trigger('click'); await flushPromises();
    expect(api.submitTest).toHaveBeenCalledWith({ testId: 't1', answers: { 0: 'HTTP' } });
    expect(w.text()).toContain('Поздравляю');
    await button(w, 'Вернуться').trigger('click'); await flushPromises();
    expect(router.currentRoute.value.path).toBe('/personalaccount');
  });
  it('reopening creates a new test with no selected answers', async () => {
    const { wrapper: first } = await render(Exam);
    await first.findAll('input')[0].setValue(); first.unmount();
    const { wrapper: second } = await render(Exam);
    expect(api.createTest).toHaveBeenCalledTimes(2);
    expect(second.findAll('input').some(r => r.element.checked)).toBe(false);
  });
  it('displays result-save failure', async () => {
    api.submitTest.mockRejectedValue(new Error('offline'));
    const { wrapper: w } = await render(Exam);
    await button(w, 'Проверить').trigger('click'); await flushPromises();
    expect(w.text()).toContain('0 из 1'); expect(w.text()).toContain('не удалось сохранить');
  });
  it('displays the exam load error and prevents submission', async () => {
    api.createTest.mockRejectedValue(new Error('offline'));
    const { wrapper: failed } = await render(Exam);
    expect(failed.get('[role=alert]').text()).toContain('Не удалось открыть тест');
    const check = button(failed, 'Проверить');
    expect(check.element.disabled).toBe(true);
    await check.trigger('click');
    expect(api.submitTest).not.toHaveBeenCalled();
  });
});
describe('account integration', () => {
  it('persists editor through API and handles failed save', async () => {
    api.updateSubject.mockResolvedValue({ ...block, questions: [{ ...questions[0], question: 'Saved' }] });
    const { wrapper: w } = await render(Account);
    await button(w, 'Открыть вопросы').trigger('click');
    await w.get('textarea').setValue('Saved'); await button(w, 'Сохранить').trigger('click'); await flushPromises();
    expect(api.updateSubject).toHaveBeenCalledWith({ subjectId: 's1', name: 'Network', questions: [{ ...questions[0], question: 'Saved' }] });
    expect(w.vm.subjects[0].questions[0].question).toBe('Saved');
    api.updateSubject.mockRejectedValue(new Error('cannot save'));
    await button(w, 'Сохранить').trigger('click'); await flushPromises(); expect(alert).toHaveBeenCalledWith('cannot save');
  });
  it('filters student subjects, allows admin all, creates and deletes', async () => {
    api.getSubjects.mockResolvedValue([block, { ...block, id: 'other', ownerId: 'other' }]);
    const { wrapper: w } = await render(Account);
    expect(w.findAll('.question-block')).toHaveLength(1);
    await w.setData({ session: { role: 'admin' } }); expect(w.findAll('.question-block')).toHaveLength(2);
    api.saveSubject.mockResolvedValue({ ...block, id: 'new' });
    await button(w, 'Добавить').trigger('click');
    const upload = w.findComponent(Upload);
    await upload.setData({ subjectName: 'New', jsonData: questions });
    await button(upload, 'самопроверки').trigger('click'); await flushPromises();
    expect(api.saveSubject).toHaveBeenCalled(); expect(w.vm.subjects[0].id).toBe('new');
    api.deleteSubject.mockResolvedValue(); api.getSubjects.mockResolvedValue([]);
    await button(w, 'Удалить').trigger('click'); await flushPromises(); expect(w.findAll('.question-block')).toHaveLength(0);
  });
  it('reports load/create/delete errors', async () => {
    api.getSubjects.mockRejectedValue(new Error('load'));
    const { wrapper: w } = await render(Account); expect(alert).toHaveBeenCalledWith('load');
    api.saveSubject.mockRejectedValue(new Error('create')); await w.vm.addNewSubject('N', questions); expect(alert).toHaveBeenCalledWith('create');
    api.deleteSubject.mockRejectedValue(new Error('delete')); await w.vm.deleteSubject('s1'); expect(alert).toHaveBeenCalledWith('delete');
  });
});
it.each([false, true])('OAuth callback success/error=%s', async failure => {
  vi.useFakeTimers();
  if (failure) api.completeSocialLogin.mockRejectedValue(new Error('Cancelled'));
  else api.completeSocialLogin.mockResolvedValue({ token: 'token' });
  const { wrapper: w, router } = await render(OAuth);
  if (failure) { expect(w.text()).toContain('Cancelled'); await vi.advanceTimersByTimeAsync(2500); }
  await flushPromises(); expect(router.currentRoute.value.name).toBe(failure ? 'home' : 'personalaccount');
});
