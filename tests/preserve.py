"""Побайтовая сверка с принятой 3.1.2, версия и целостность автономной оболочки."""
from pathlib import Path
from hashlib import sha256
import json,re,sys
root,base=[Path(x) for x in sys.argv[1:3]]
before=(base/'index.html').read_bytes()
after=(root/'index.html').read_bytes()
worker=(root/'sw.js').read_text('utf-8')
def verify(ok,label):
    if not ok: raise AssertionError(label)
    print('PASS',label)
verify(sha256(before).hexdigest()=='c6e692e9c4421481ac3c767d6219660d8fddc7f5cb9369d6d15ebdd4513c7a4b','3.1.2')
verify(sha256((base/'sw.js').read_bytes()).hexdigest()=='5c4b2ae89eb16baa29c2b1b93a70158f522cb4557f311536b734f8609b625573','SW 3.1.2')
for a,b in [('function lessonWorker()', 'const esc=v=>'), ('const oldKey=', 'const sum=(s,ks)=>'),
            ('function validExtra(o)', 'function addReadingTools(hash)'),('function difference(', 'function isDue21('),
            ('function sqlPositionWritable()', 'function openSQLReset()'),('function openSQLReset()', 'choose();scope.focus(')]:
    def region(src):
        return src[src.index(a.encode()):src.index(b.encode(),src.index(a.encode())+1)]
    verify(region(before)==region(after),a+' … '+b)
for marker in ['const chapters=','const fresh=','const courseMap=','const [banks3,quests3]=','const slice3=','const checks21=','<script type="application/json" id="lvPack">']:
    def line(src):return src.split(marker.encode(),1)[1].split(b'\n',1)[0]
    verify(line(before)==line(after),marker+' '+sha256(line(before)).hexdigest())
def array(src,marker):return json.JSONDecoder().raw_decode(src.split(marker.encode(),1)[1].decode('utf-8').lstrip())[0]
verify(array(before,'const fnDeck=')==array(after,'const fnDeck=') and len(array(after,'const fnDeck='))==64,'Справочник · 64 карточки')
ch=array(after,'const chapters=')
verify(len(ch)==24 and sum(len(x['tasks']) for x in ch.values())==116,'Задания 02–25 · 116')
verify(len(array(after,'const [banks3,quests3]=')[1])==21,'Смешанные задачи · 21')
verify(len(array(after,'const fresh='))==24,'Перенос · 24')
imgs=lambda src:re.findall(rb'src="data:image/[^"]{50000,}"',src)
verify(len(imgs(after))==4 and imgs(before)==imgs(after),'Иллюстрации и PNG')
for file in ['index.html','manifest.webmanifest','mark.svg','mark-192.png','mark-512.png']:
    data=(root/file).read_bytes()
    if file!='index.html': verify(data==(base/file).read_bytes(),file)
    verify(sha256(data).hexdigest() in worker,'SW · '+file+' '+sha256(data).hexdigest())
verify(('3.2.0-'+sha256(after).hexdigest()[:12]) in worker,'Имя кэша')
print('PASS')
