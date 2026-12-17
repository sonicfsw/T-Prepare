import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {readFile,writeFile} from 'node:fs/promises'
import {randomUUID} from 'node:crypto'
const final=process.argv[2]==='final'
const browser=await chromium.launch({channel:'chrome',headless:true,...(process.env.PASSIVE ? {proxy:{server:"http://127.0.0.1:18090",bypass:"<-loopback>"}} : {})})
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
 const results=[]
 for(const [url,mime] of [[site+'/','text/html'],[site+'/personalaccount','text/html'],[site+'/admin','text/html'],[site+'/assets/index-Du7twxj7.css','text/css'],[site+'/assets/TinkoffSans-Regular-ng8UzQc7.ttf','font/ttf'],[base+'/health/','application/json'],[base+'/auth/csrf/','application/json']]){
  const resp=await fetch(url)
  const h=Object.fromEntries(['content-type','x-content-type-options','x-frame-options','content-security-policy','server','strict-transport-security'].map(k=>[k,resp.headers.get(k)]))
  results.push({url,status:resp.status,headers:h,cookieAttributes:resp.headers.get('set-cookie')?.split(';').slice(1).filter(x=>!/expires/i.test(x))})
  await writeFile('TC-28.json',JSON.stringify(results,null,2))
  assert.equal(resp.status,200)
  assert.equal(h['content-type'].split(';')[0],mime)
  assert.equal(h['x-content-type-options'],'nosniff')
  assert.equal(h['x-frame-options'],'DENY')
  assert.ok(!h.server||h.server==='T-Prepare')
  const dirs=h['content-security-policy'].split(';').map(x=>x.trim())
  for(const rule of ["default-src 'self'","frame-ancestors 'none'","object-src 'none'",...(url.startsWith(site)?["style-src 'self'","form-action 'self'"]:[])])assert.ok(dirs.includes(rule))
  if(mime==='text/html')assert.doesNotMatch(await resp.text(),/fonts.googleapis|fonts.gstatic/)
 }
 console.log('TC-28 OK localhost HTTP 7 GET, MIME, CSP, DENY, nosniff, no server version')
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
  if(name==='TC-02'||name==='admin')return
  if(name==='TC-04')await p.locator('textarea').nth(1).scrollIntoViewIfNeeded()
  await p.waitForTimeout(350)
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
 await p.setInputFiles('#fileInput',{name:'invalid.csv',mimeType:'text/csv',buffer:Buffer.from('test')})
 await p.getByText(/Пожалуйста, загрузите JSON/).waitFor()
 assert.equal((await api('/subjects/',null,student.token)).subjects.length,1)
 console.log('TC-14 OK error, no new block')
 await p.reload()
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
 assert.ok(test.questions.every(q=>Object.keys(q).sort().join()==='id,options,question'))
 console.log('TC-19 OK public snapshot')
 const result=(await (await submitted).json()).result
 assert.equal(result.correct_count,1)
 await p.getByText(/1 из 2/).waitFor()
 const {token}=await api('/auth/login/',{email:email('student'),password})
 const {stats}=await api('/subjects/'+test.subject_id+'/stats/',null,token)
 assert.equal(stats.average_percent,50)
 await shot('TC-05')
 console.log('TC-05 OK',stats.attempts,stats.average_percent)
 await p.goto(site+'/personalaccount')
 await p.reload()
 const history=await api('/results/',null,token)
 assert.equal(history.results.length,1)
 const savedResult=(await api('/results/'+result._id+'/',null,token)).result
 assert.equal(savedResult.correct_count/savedResult.total,0.5)
 console.log('TC-21 OK 50% in API history and 1/2 on screen')
 await p.route('**/subjects/*/tests/',route=>route.fulfill({status:503,json:{message:'offline'}}))
 await p.goto(site+'/exam?subjectId='+test.subject_id)
 await p.getByText(/Не удалось открыть тест/).waitFor()
 assert.ok(await p.locator('.check-btn').isDisabled())
 console.log('TC-27 OK simulated 503, disabled')
 await p.goto(site+'/personalaccount')
 const signedOut=p.waitForResponse(r=>r.url().endsWith('/logout/')&&r.status()===200)
 await p.click('.page-header__logout')
 await signedOut
 await p.waitForURL(site+'/')
 const call=async(path,method='GET',data,token,status=200,csrf=true)=>{
  const headers={}
  if(token)headers.Authorization='Bearer '+token
  if(method!='GET'){
   const ticket=await fetch(base+'/auth/csrf/')
   headers.Cookie=ticket.headers.get('set-cookie').split(';')[0]
   if(csrf)headers['X-CSRFToken']=(await ticket.json()).token
  }
  if(!(data instanceof FormData))headers['Content-Type']='application/json'
  const r=await fetch(base+path,{method,headers,body:data instanceof FormData?data:JSON.stringify(data)})
  assert.equal(r.status,status,path+' '+r.status)
  return r.json().catch(()=>({}))
 }
 const reg=async name=>(await call('/auth/register/','POST',{username:name,email:email(name),password},null,201)).user
 const auth=async(name,pw=password,status=200)=>call('/auth/login/','POST',{email:email(name),password:pw},null,status)
 const profile=(key,status=200)=>call('/auth/me/','GET',undefined,key,status)
 const tester=await reg('tester')
 const first=await auth('tester')
 const second=await auth('tester')
 assert.ok(!('password' in tester))
 assert.equal((await profile(first.token)).user.id,tester.id)
 console.log('TC-06 OK 201 200')
 await call('/auth/register/','POST',{username:'tester',email:' '+email('tester').toUpperCase()+' ',password},null,400)
 const admin=(await auth('admin')).token
 const users=await call('/admin/users/','GET',undefined,admin)
 assert.equal(users.users.filter(u=>u.email===email('tester')).length,1)
 console.log('TC-07 OK 400 count=1')
 assert.ok(!(await profile(null,401)).user)
 console.log('TC-08 OK 401')
 await call('/auth/logout/','POST',{},first.token)
 await profile(first.token,401);await profile(second.token)
 const pair=[]
 for(let n=0;n<2;n++){
  const page=await browser.newPage()
  await page.route('**/*',r=>[base,site].some(u=>r.request().url().startsWith(u))?r.continue():r.abort())
  await page.goto(site)
  await page.click('.page-home__startbtn')
  await page.fill('#email',email('tester'))
  await page.fill('#password',password)
  await page.click('.popUp__btn-login')
  await page.waitForURL('**/personalaccount')
  const key=await page.evaluate(()=>JSON.parse(localStorage.getItem('tprepare.session')).token)
  assert.equal((await profile(key)).user.id,tester.id)
  pair.push({page,key})
 }
 assert.notEqual(pair[0].page.context(),pair[1].page.context())
 await pair[0].page.click('.page-header__logout')
 await pair[0].page.waitForURL(site+'/')
 await profile(pair[0].key,401)
 await pair[1].page.reload()
 await pair[1].page.locator('.page-header__logout').waitFor()
 assert.equal((await profile(pair[1].key)).user.id,tester.id)
 for(const {page} of pair)await page.close()
 console.log('TC-09 OK 401 200 independent Chrome contexts')
 const third=await auth('tester')
 const updated=randomUUID()+'Aa1'
 await call('/auth/change-password/','POST',{current_password:password,new_password:updated},second.token)
 await profile(second.token,401);await profile(third.token,401)
 await auth('tester',password,401)
 const newKey=(await auth('tester',updated)).token
 await profile(newKey)
 console.log('TC-10 OK 401 401 401 200')
 const inactive=await reg('inactive')
 const inactiveKey=(await auth('inactive')).token
 const other=(await auth('student')).token
 const list=async()=> (await api('/subjects/',null,other)).subjects
 const count=(await list()).length
 await call('/subjects/','POST',{name:'NoToken',questions},other,403,false)
 assert.equal((await list()).length,count)
 console.log('TC-13 OK 403 without header, 201 through UI')
 const upload=async(name,content,status)=>{
  const fd=new FormData();fd.append('name','Import');fd.append('file',new Blob([content]),name)
  return call('/subjects/','POST',fd,other,status)
 }
 await upload('broken.json','{',400);assert.equal((await list()).length,count)
 console.log('TC-15 OK 400 count unchanged')
 const doc=(await upload('questions.docx',await readFile('/tmp/tpf17/questions.docx'),201)).subject
 const reread=await api('/subjects/'+doc._id+'/',null,other)
 assert.deepEqual(reread.subject.questions.map(q=>q.question),['Какой протокол?','Какой формат?'])
 assert.ok(reread.subject.questions.every(q=>q.correct_answer && q.wrong_answers.length===3))
 console.log('TC-16 OK 201 200 two questions with template answers')
 const itemPath='/subjects/'+doc._id+'/'
 const denied=await call(itemPath,'GET',undefined,newKey,404)
 assert.ok(!denied.subject&&!denied.questions)
 console.log('TC-17 OK 404')
 await call(itemPath,'PUT',{questions},newKey,404)
 assert.deepEqual((await api(itemPath,null,other)).subject.questions,doc.questions)
 console.log('TC-18 OK 404 unchanged')
 const dirty={question:'Unique?',correct_answer:' yes ',wrong_answers:[' yes',' a ', 'a',' b','c','d']}
 const unique=(await upload('unique.json',JSON.stringify([dirty]),201)).subject.questions[0]
 assert.deepEqual(unique.wrong_answers,['a','b','c'])
 console.log('TC-20 OK yes excluded, ordered a b c')
 assert.ok(!(await call('/admin/users/','GET',undefined,other,403)).users)
 console.log('TC-23 OK 403')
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
 assert.ok(await p.locator('.admin-panel__stat-value').count()>=2)
 console.log('TC-22 OK counters and audit')
 const log=(await api('/audit/',null,admin)).audit
 const uid=(await profile(other)).user.id
 assert.ok(['auth.login_success','test.submit'].every(ev=>log.some(a=>a.user_id===uid&&a.event===ev)))
 console.log('TC-25 OK matched both events to student')
 assert.ok(backup.users.every(u=>!('password' in u||'token_version' in u)))
 assert.ok(backup.subjects.length && backup.tests.length && backup.audit.length)
 console.log('TC-26 OK users, subjects, tests, results, audit')
 const change=async(name,action)=>{
  const row=p.locator('tbody tr').filter({hasText:email(name)})
  const reply=p.waitForResponse(r=>r.request().method()==='PUT'&&r.url().includes('/admin/users/'))
  await action(row);assert.equal((await reply).status(),200)
 }
 await change('inactive',r=>r.locator('input[type=checkbox]').uncheck())
 await auth('inactive',password,401);await profile(inactiveKey,401)
 console.log('TC-11 OK 401 401')
 await change('tester',r=>r.locator('select').selectOption('admin'))
 const promoted=await auth('tester',updated)
 assert.equal((await profile(promoted.token)).user.role,'admin')
 await api('/admin/users/',null,promoted.token)
 console.log('TC-24 OK admin role and access')
 console.log('Admin OK')
 assert.deepEqual(errors,[])
}finally{await browser.close()}
