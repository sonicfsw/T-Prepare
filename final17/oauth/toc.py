from pypdf import PdfReader
from docx import Document
import json,re
from pathlib import Path
def norm(s):return re.sub(r'[^a-zа-яё0-9]','',s.lower())
d=Document('T-Prepare-note.docx')
pdf=PdfReader('/tmp/tpf17/render12/T-Prepare-note.pdf')
pages=[p.extract_text() for p in pdf.pages]
Path('/tmp/tpf17/text12.json').write_text(json.dumps(pages,ensure_ascii=False))
toc={'pages':len(pages)}
for i in range(52,112):
 t=d.paragraphs[i].text.split('\t')[0]
 if i>=110:t=t.split('.')[0]
 matches=[n+1 for n,p in enumerate(pages) if n>=(98 if i>=110 else 5) and norm(t) in norm(p)]
 if not matches:print(i,t)
 else:toc[i]=matches[0]
print(toc)
print('small',[(i+1,len(p.strip()))for i,p in enumerate(pages) if len(p.strip())<68])
Path('toc.json').write_text(json.dumps(toc))
