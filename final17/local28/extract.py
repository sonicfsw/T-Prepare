from pathlib import Path
from docx import Document
import json,re
f=max(Path.home().glob('Downloads/T-Prepare-Поясн*.docx'),key=lambda p:p.stat().st_mtime)
d=Document(f)
print(f,len(d.paragraphs),len(d.tables))
for i in (543,552,671,673,675):
 p=d.paragraphs[i]
 id=p._p.xpath('.//a:blip/@r:embed')[0]
 im=d.part.related_parts[id]
 path=Path('evidence/archive')/(str(i)+'.'+im.content_type.split('/')[1])
 path.write_bytes(im.blob)
print('yellow cells',[(j,i) for j,t in enumerate(d.tables) for i,r in enumerate(t.rows) if 'yellow' in r._tr.xml or 'FFFF00' in r._tr.xml][:40])
print('yellow paragraphs',[i for i,p in enumerate(d.paragraphs) if 'FFFF00' in p._p.xml or 'yellow' in p._p.xml])
print('sections',len(d.sections),[(s.page_width.cm,s.page_height.cm) for s in d.sections][:6])
print('first fields',d.paragraphs[52]._p.xml[-600:])
for i in [317,318,319,445,446,447,448,449,450,477,478,479,480,481,482,483,484,550,575,576,622]:
 print(i,d.paragraphs[i].text[:105])
