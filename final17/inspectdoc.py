from docx import Document
from pathlib import Path
f=max(Path.home().glob('Downloads/T-Prepare-Поясн*.docx'),key=lambda p:p.stat().st_mtime)
d=Document(f)
print(len(d.paragraphs),len(d.tables),len(d.inline_shapes))
with open('/tmp/tpr17/doc.txt','w') as out:
 for i,p in enumerate(d.paragraphs):
  print(i,p.style.name,'Y' if 'yellow' in p._p.xml else '-',p.text,file=out)
 for j,t in enumerate(d.tables):
  print('TABLE',j,len(t.rows),[c.text[:36] for c in t.rows[0].cells])
  for row in t.rows:print('T',j,'|'.join(c.text for c in row.cells),file=out)
