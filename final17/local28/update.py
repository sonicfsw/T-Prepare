from pathlib import Path
import json,re
p=Path('evidence')
variants=['original','standard','transformed']
checks={}
for name in variants:
 log=(p/name/'smoke.log').read_text()
 assert set(map(int,re.findall(r'TC-(\d+) OK',log)))==set(range(1,29))-{12}
 assert 'TC-09 OK 401 200 independent' in log
 assert 'TC-21 OK 50% in API history and 1/2 on screen' in log
 codes=[int(re.search(x,log).group(1)) for x in [r'POST /auth/login/ (\d+)\nGET /subjects/ 200\nTC-01',r'POST /auth/login/ (\d+)\nTC-02',r'POST /subjects/ (\d+)\nTC-03',r'PUT /subjects/\w+/ (\d+)',r'POST /tests/\w+/submit/ (\d+)']]
 assert codes==[200,401,201,200,201]
 checks[name]=dict(codes=codes,result='1/2',percent=50,attempts=1,log=name+'/smoke.log')
 assert len(json.loads((p/name/'TC-28.json').read_text()))==7
assert checks['standard']['codes']==checks['transformed']['codes']
(p/'TC-29.json').write_text(json.dumps(checks,indent=2))
intro='17 декабря 2026 г. · 47f4ad9 · Из 29 сценариев автоматически пройдены 28, включая 23 из 24 в диапазоне TC-06–TC-29. TC-12 ожидает реального входа Google. Ручная приёмка не проводилась. TC-09 проверен в двух независимых сеансах Chrome. Для TC-21 история запрошена через API. TC-28 проверен на localhost по HTTP без внешнего прокси и HTTPS. В TC-29 сопоставлены коды ответов, результат и история.'
s=Path('../protocol.py').read_text()
s=s.replace('(12,28,29)','(12,29)').replace('(12,28)','(12,)').replace('4,5,11','4,5,9,11').replace('две независимые авторизации через API','два сеанса Chrome после выхода из первого и обновления второго').replace(',tr:nth-child(28)','')
s=s.replace(next(x for x in s.splitlines() if x.startswith('Внешнее развёртывание')), 'Vite Preview и Django на 127.0.0.1|Открыть три страницы, CSS, шрифт, health и csrf. Сверить заголовки с разделом 5.3|Верные MIME, CSP, DENY, nosniff, версия сервера скрыта|Семь ответов 200 на каждой конфигурации. CSP запрещает встраивание. API сообщает T-Prepare без версии. Cookie CSRF имеет HttpOnly и SameSite=Lax. Secure и HSTS отсутствуют на локальном HTTP')
s=s.replace(next(x for x in s.splitlines() if x.startswith('intro=')),'intro='+repr(intro))
s=s.replace(' htmlrows.append(',''' if i==28:links=[v+'/TC-28.json' for v in ('original','standard','transformed')]+['cases.mjs']
 if i==29:links+=['TC-29.json','standard/TC-05.png','transformed/TC-05.png']
 htmlrows.append(''')
Path('protocol.py').write_text(s)
f=p/'README.md'
s=f.read_text().replace('26 локальных','27 локальных').replace('TC-12 и TC-28 требуют внешнего стенда.', 'TC-28 пройден локально. TC-12 ожидает Google OAuth.').replace('в каждом smoke.log и снимки.', 'в каждом smoke.log, TC-28.json и снимки. Сравнение в TC-29.json.')
f.write_text(s.replace('## Проверки и выводы',intro+'\n\n## Проверки и выводы'))
f=p/'owner.md'
f.write_text(f.read_text().replace('## TC-28','## Дополнительная проверка после публикации\n\nTC-28 пройден локально. Внешний HTTPS и прокси в этот прогон не входили.'))
Path('pack.py').write_text(Path('../pack.py').read_text().replace('==26',"==(26 if folder=='zap' else 27)"))
