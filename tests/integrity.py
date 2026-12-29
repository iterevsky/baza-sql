"""Целостность 3.2.0 относительно фактического HTML 3.1.1."""
from hashlib import sha256
from pathlib import Path
import re
import sys

new,old=map(Path,sys.argv[1:3])
prev=(old/'index.html').read_bytes()
cur=(new/'index.html').read_bytes()
digest=sha256(cur).hexdigest()
def check(ok,label):
    if not ok:raise AssertionError(label)
    print('PASS',label)

check(sha256(prev).hexdigest()=='4c4ffa065b4e2ca0740fda82223030909721095dac9a48597fae93117347a843','3.1.1')
check(digest in (new/'sw.js').read_text(),'Полный хеш HTML в sw.js')
check('SQL · 3.2.0' in cur.decode() and ('3.2.0-'+digest[:12]) in (new/'sw.js').read_text(),digest)
for f in ('manifest.webmanifest','.nojekyll','mark.svg','mark-192.png','mark-512.png'):
    check((old/f).read_bytes()==(new/f).read_bytes(),f)
for key in [b'<style>',b'<script type="application/json" id="lvPack">',b'const chapters=',b'const fresh=',b'const checks21=',b'const [banks3,quests3]=',b'const slice3=']:
    def data(doc):
        if key==b'<style>':return doc.split(key,1)[1].split(b'</style>',1)[0]
        return doc.split(key,1)[1].split(b'\n',1)[0]
    check(data(cur)==data(prev),key.decode()+' '+sha256(data(cur)).hexdigest())
for start,end in [(b'function lessonWorker()',b'const esc=v=>'),(b'function difference(',b'function isDue21(')]:
    def region(doc):return doc[doc.index(start):doc.index(end)]
    check(region(cur)==region(prev),start.decode())
images=lambda doc:re.findall(rb'src="data:image/[^"]{50000,}"',doc)
check(len(images(cur))==4 and images(cur)==images(prev),'3 иллюстрации и исходный PNG')
check((new/'README.md').is_file() and (new/'AGENTS.md').is_file(),'README.md и AGENTS.md')
