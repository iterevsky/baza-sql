"""П08. Из настоящего экспорта 3.1.2 на широком экране в 3.2.0 на узком."""
import hashlib,os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from first import require,site
from journal import backup,restore
new,old=[Path(s).resolve()/'index.html' for s in sys.argv[1:3]]
require(hashlib.sha256(old.read_bytes()).hexdigest()=='c6e692e9c4421481ac3c767d6219660d8fddc7f5cb9369d6d15ebdd4513c7a4b','Нет 3.1.2')
sql='SELECT 8675309;'
with sync_playwright() as p,site(old,False) as src,site(new,False) as dst:
    b=p.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    print(b.version,hashlib.sha256(new.read_bytes()).hexdigest())
    g=b.new_page(viewport={'width':1440,'height':900})
    g.set_default_timeout(100000)
    g.goto(src+'#c12-2')
    g.fill('#sql',sql)
    g.wait_for_function("localStorage['baza-sql-full-01']?.includes('8675309')")
    g.evaluate("scrollTo(0,508)")
    g.wait_for_timeout(500)
    y=g.locator('#sql').bounding_box()['y']
    doc=backup(g)
    pos=doc['sqlPosition']
    print('3.1.2',pos,'верх SQL',y)
    require(pos['y']==508 and abs(y-pos['off'])<3,'В 3.1.2 при y508 должен быть выбран редактор')
    g.close()
    g=b.new_page(viewport={'width':390,'height':780})
    g.set_default_timeout(100000)
    g.goto(dst)
    restore(g,doc)
    y1=g.locator('#sql').bounding_box()['y']
    print('3.2.0',g.url.split('#')[-1],'верх SQL',y1,g.input_value('#sql'))
    require(g.url.endswith('#c12-2') and abs(y1-y)<3 and g.input_value('#sql')==sql,'Не восстановлен редактор')
    g.reload()
    require(g.input_value('#sql')==sql and abs(g.locator('#sql').bounding_box()['y']-y)<3,'После reload смещение редактора')
    print('PASS')
    b.close()
