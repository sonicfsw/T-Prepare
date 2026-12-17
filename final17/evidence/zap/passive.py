import json,os,pathlib,time,subprocess,urllib.request as u,urllib.parse as p,secrets,sys,re
from pathlib import Path
root=Path.cwd()
out=Path(os.environ['R'])/'zap'
out.mkdir(exist_ok=True)
key=secrets.token_hex(25)
base='http://127.0.0.1:18090/'
def get(route,**data):
 req=u.Request(base+route+'/?'+p.urlencode(data),headers={'X-ZAP-API-Key':key})
 return u.urlopen(req,timeout=30).read()
def call(route,**data):return json.loads(get('JSON/'+route,**data))
os.umask(0o077)
from tempfile import mkdtemp
home=Path(mkdtemp(dir=root))
(home/'zap.properties').write_text('api.key='+key+'\n')
java=next(Path('/tmp/tp17-home').rglob('bin/java'))
jar=next(Path('native').glob('*/zap-*.jar')).resolve()
env=os.environ.copy()
run=subprocess.Popen([str(java),'-Xmx768m','-jar',str(jar),'-daemon','-silent','-host','127.0.0.1','-port','18090','-dir',str(home),'-configfile',str(home/'zap.properties'),'-config','connection.checkForUpdates=false','-config','autoupdate.checkOnStart=false','-config','autoupdate.downloadNewRelease=false','-config','autoupdate.installAddonUpdates=false','-config','autoupdate.installScannerRules=false','-config','autoupdate.reportReleaseAddons=false','-config','autoupdate.reportBetaAddons=false','-config','autoupdate.reportAlphaAddons=false','-config','network.localServers.mainProxy.address=127.0.0.1'],cwd=jar.parent,stdout=open(root/'zap.log','w'),stderr=subprocess.STDOUT)
try:
 for i in range(120):
  try:
   version=call('core/view/version');break
  except OSError:
   if run.poll()!=None:raise
   time.sleep(1)
 else:raise RuntimeError('ZAP unavailable')
 print(version,flush=True)
 call('core/action/setMode',mode='safe')
 mode=call('core/view/mode')
 assert mode['mode']=='safe'
 call('context/action/newContext',contextName='TPrepareLocal')
 scope=r'http://127\.0\.0\.1:(?:5173|18080)/.*'
 call('context/action/includeInContext',contextName='TPrepareLocal',regex=scope)
 call('context/action/setContextInScope',contextName='TPrepareLocal',booleanInScope='true')
 call('pscan/action/setScanOnlyInScope',onlyInScope='true')
 rules=call('pscan/view/scanners')
 (out/'scanners.json').write_text(json.dumps(rules,indent=2))
 print('Configured',mode,flush=True)
 env['PASSIVE']='1'
 result=subprocess.run(['bash','ui.sh','zap'],env=env)
 counts=[]
 for i in range(120):
  time.sleep(1)
  counts.append(int(call('pscan/view/recordsToScan')['recordsToScan']))
  if counts[-4:]==[0,0,0,0]:break
 assert counts[-4:]==[0,0,0,0]
 sites=call('core/view/sites')['sites']
 print(sites,counts)
 messages=call('core/view/messages',start=0,count=500)['messages']
 rows=[]
 for m in messages:
  req=m['requestHeader'].splitlines()[0].split()
  if not re.fullmatch(scope,req[1]):continue
  headers=m['responseHeader'].splitlines()
  rows.append([req[0],req[1].split('?')[0],headers[0],*[x for x in headers if x.lower().startswith(('content-security-policy:', 'x-frame-options:', 'x-content-type-options:', 'content-type:', 'server:', 'referrer-policy:','cache-control:'))]])
 (out/'headers.json').write_text(json.dumps(rows,indent=2))
 (out/'configuration.json').write_text(json.dumps(dict(version=version,mode=mode,scope=scope,sites=sites,proxy=base,recordsToScan=counts,messages=len(rows),sha=(out.parent/'base.txt').read_text().strip(),automated=True),indent=2))
 for fmt in ['json','html']:
  data=get('OTHER/core/other/'+fmt+'report')
  (root/('report.'+fmt)).write_bytes(data)
 print('Saved',len(rows),result.returncode,flush=True)
 result.check_returncode()
finally:
 try:call('core/action/shutdown')
 except Exception:pass
 try:run.wait(timeout=15)
 except subprocess.TimeoutExpired:run.terminate()
