from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re,hashlib,json,io
root=Path('evidence')
with ZipFile('source.zip') as z:
 assert z.testzip() is None
 assert all(not x.endswith(('.env','.sqlite3','.pyc')) for x in z.namelist())
 print('source',z.comment.decode(),len(z.namelist()))
with ZipFile('evidence/build/client.zip') as a,ZipFile('evidence/build/client-obfuscated.zip') as b:
 assert set(a.namelist())==set(b.namelist())
 for name in a.namelist():
  assert (a.read(name)!=b.read(name))==name.endswith('.js')
 print('JS transformed',len([x for x in a.namelist() if x.endswith('.js')]))
for folder in ['original','standard','transformed','zap']:
 log=(root/folder/'smoke.log').read_text()
 assert len(set(re.findall('TC-[0-9]+ OK',log)))==(26 if folder=='zap' else 27)
 assert 'Admin OK' in log and 'TC-05 OK 1 50' in log
assert json.load(open(root/'gate.json'))['projectStatus']['status']=='OK'
assert len(json.load(open(root/'pip-audit.json'))['dependencies'])==45
assert all(x.get('vulns')==[] for x in json.load(open(root/'pip-audit.json'))['dependencies'])
assert json.load(open(root/'npm-audit.json'))['metadata']['vulnerabilities']['total']==0
assert json.load(open(root/'safety.json'))==[]
assert json.load(open(root/'issues.json'))['total']==0
for file in re.findall('href="([^"]+)"',(root/'TC-01-29.html').read_text()):
 assert (root/file).is_file()
out=Path('T-Prepare-47f4ad9-evidence.zip')
with ZipFile(out,'w',ZIP_DEFLATED) as z:
 for p in sorted(root.rglob('*')):
  if p.is_dir() or p.name.startswith('.') or (p.parent.name=='archive' and p.suffix=='.png' and p.name!='552.png'):continue
  data=p.read_bytes()
  if p.suffix not in ['.png','.zip']:
   s=data.decode().replace('/Users/sonic_fsw/T-Prepare-1/final17/evidence/','').replace('dependencies/requirements.txt','requirements.txt')
   if p.suffix=='.log':
    s=re.sub(r'\b[\w.-]+@example\.(?:com|org)','[test-address]',s)
    s=re.sub(r'(?<=/)[a-f0-9]{24}(?=/)','{id}',s)
   assert not re.search(r'sonic_fsw|Bearer [a-zA-Z0-9_]{20}|squ_[a-zA-Z0-9]{20}|sqp_[a-zA-Z0-9]{20}|-----BEGIN [A-Z ]*PRIVATE KEY',s),p
   if p.suffix=='.json':json.loads(s)
   data=s.encode()
  z.writestr(str(p.relative_to(root)),data)
with ZipFile(out) as z:
 assert z.testzip() is None
 for line in z.read('SHA256SUMS').decode().splitlines():
  h,file=line.split()
  assert hashlib.sha256(z.read(file)).hexdigest()==h
  with ZipFile(io.BytesIO(z.read(file))) as zz:assert zz.testzip() is None
 print('verified',len(z.namelist()),out.stat().st_size)
