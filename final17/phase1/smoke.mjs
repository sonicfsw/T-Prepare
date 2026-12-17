import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {randomUUID} from 'node:crypto'
const final=process.argv[2]==='final'
const browser=await chromium.launch({channel:'chrome',headless:true})
console.log(browser.version(),process.argv.slice(2))
const id=randomUUID().slice(0,8)
const base='http://127.0.0.1:18080/api'
const site='http://127.0.0.1:5173'
const password=randomUUID()+'Tc1'
const email=name=>name+id+'@example.com'
const api=async(path,data,token)=>{
 const csrf=await fetch(base+'/auth/csrf/')
 const cookie=csrf.headers.get('set-cookie').split(';')[0]
 const ticket=(await csrf.json()).token
 const r=await fetch(base+path,{method:data?'POST':'GET',headers:{Cookie:cookie,'X-CSRFToken':ticket,'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:data?JSON.stringify(data):undefined})
 assert.ok(r.ok,path+' '+r.status)
 return r.json()
}
try {
 for(const role of ['admin','student']){
  const {user}=await api('/auth/register/',{username:role,email:email(role),password})
  assert.equal(user.role,role)
 }
 const p=await browser.newPage()
 p.setDefaultTimeout(45000)
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 p.on('console',msg=>{if(msg.type()==='error'&&msg.text().includes('Content Security Policy'))errors.push(msg.text())})
 p.on('response',r=>{if(r.url().startsWith(base)&&r.request().method()!=='OPTIONS')console.log(r.request().method(),r.url().slice(base.length),r.status())})
 await p.route('**/*',route=>[base,site].some(u=>route.request().url().startsWith(u))?route.continue():route.abort())
 const login=async(role,pass=password)=>{
  await p.goto(site)
  await p.click('.page-home__startbtn')
  await p.fill('#email',email(role))
  await p.fill('#password',pass)
  await p.click('.popUp__btn-login')
  if(pass===password)await p.waitForURL('**/personalaccount')
 }
 const shot=async name=>{
  if(final)await p.screenshot({path:'./'+name+'.png',fullPage:true})
 }
 const student=await api('/auth/login/',{email:email('student'),password})
 await api('/subjects/',{name:'Контрольный блок',questions:[{question:'Test?',correct_answer:'A',wrong_answers:['B','C','D']}]},student.token)
 await login('student')
 await p.getByText('Контрольный блок',{exact:true}).waitFor()
 await shot('TC-01')
 console.log('TC-01 OK')
 await p.click('.page-header__logout')
 await p.waitForURL(site+'/')
 await login('student','Invalid123')
 await p.getByText('Неверная почта или пароль.',{exact:true}).waitFor()
 await shot('TC-02')
 await p.goto(site+'/personalaccount')
 await p.waitForURL('**/?auth=required')
 console.log('TC-02 OK')
 await login('student')
 await p.click('.profile__newblock-btn')
 await p.fill('.upload__input','Network')
 const questions=[{question:'Protocol?',correct_answer:'HTTP',wrong_answers:['FTP','SMTP','SSH']},{question:'Format?',correct_answer:'JSON',wrong_answers:['PNG','MP3','EXE']}]
 await p.setInputFiles('#fileInput',{name:'questions.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(questions))})
 await p.click('.upload__btn')
 const edit=async()=>{await p.getByText('Открыть вопросы для блока "Network"',{exact:true}).click();await p.click('.toggle-btn')}
 await edit()
 const fields=()=>p.locator('.popup__input').evaluateAll(items=>items.map(el=>el.value))
 const expected=questions.flatMap(q=>[q.correct_answer,...q.wrong_answers])
 assert.deepEqual(await fields(),expected)
 assert.deepEqual(await p.locator('textarea').evaluateAll(items=>items.map(el=>el.value)),questions.map(q=>q.question))
 await shot('TC-03')
 console.log('TC-03 OK')
 await p.locator('textarea').nth(1).fill('Data format?')
 const saved=p.waitForResponse(r=>r.request().method()==='PUT')
 await p.getByText('Сохранить',{exact:true}).click()
 assert.equal((await saved).status(),200)
 await p.reload()
 await edit()
 assert.equal(await p.locator('textarea').nth(1).inputValue(),'Data format?')
 assert.deepEqual(await fields(),expected)
 await shot('TC-04')
 console.log('TC-04 OK')
 const started=p.waitForResponse(r=>r.url().endsWith('/tests/')&&r.status()===201)
 await p.getByText('Создать тест',{exact:true}).click()
 const {test}=await (await started).json()
 if(final)assert.ok(test.questions.every(q=>!('correct_answer' in q||'wrong_answers' in q)))
 for(const answer of ['HTTP','PNG'])await p.getByText(answer,{exact:true}).click()
 const submitted=p.waitForResponse(r=>r.url().endsWith('/submit/')&&r.status()===201)
 await p.click('.check-btn')
 assert.equal((await (await submitted).json()).result.correct_count,1)
 await p.getByText(/1 из 2/).waitFor()
 const {token}=await api('/auth/login/',{email:email('student'),password})
 const {stats}=await api('/subjects/'+test.subject_id+'/stats/',null,token)
 assert.equal(stats.average_percent,50)
 await shot('TC-05')
 console.log('TC-05 OK',stats.attempts,stats.average_percent)
 const signedOut=p.waitForResponse(r=>r.url().endsWith('/logout/')&&r.status()===200)
 await p.click('.page-header__logout')
 await signedOut
 await p.waitForURL(site+'/')
 await login('admin')
 await p.goto(site+'/admin')
 await p.getByText('Журнал событий безопасности').waitFor()
 await p.getByText('auth.login_success').first().waitFor()
 const downloaded=p.waitForEvent('download')
 await p.click('.admin-panel__button--dark')
 const backup=JSON.parse(await readFile(await (await downloaded).path()))
 if(final)assert.ok(backup.users.every(u=>!('password' in u)))
 assert.equal(backup.results.length,1)
 for(const event of ['subject.update','test.submit'])await p.getByText(event,{exact:true}).first().waitFor()
 await shot('admin')
 console.log('Admin OK')
 assert.deepEqual(errors,[])
}finally{await browser.close()}
