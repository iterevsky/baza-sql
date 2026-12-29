"""Маршруты, темы, клавиатура, локальные подсказки, печать, обновление и оглавление."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import shutil
import sys
from playwright.sync_api import sync_playwright
from first import site, require
from journal import backup, restore, data, wait

root=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parents[1]).resolve()
old=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else root.parent/'3.1.1'
digest=hashlib.sha256((root/'index.html').read_bytes()).hexdigest()
cache='3.2.0-'+digest[:12]
errors=[]

def go(h,sel):
    pg.evaluate("h=>location.hash=h",h)
    pg.wait_for_selector(sel)
    pg.wait_for_function("h=>location.hash==='#'+h",arg=h)
    pg.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(1))))")

def swap(source,folder):
    for name in ['index.html','sw.js','manifest.webmanifest','mark.svg','mark-192.png','mark-512.png']:
        shutil.copyfile(source/name,folder/name)

def clip(button,field):
    pg.click(button)
    pg.wait_for_function("() => /Скопировано|Вопрос скопирован/.test(document.querySelector('#panel[open] #ruleMsg, #aiStatus')?.textContent)")
    text=pg.evaluate('navigator.clipboard.readText()')
    require(text==pg.input_value(field),'Буфер и предварительный просмотр не совпали')
    return text

def screens():
    routes={'home':'#topCTA .go','intro-3':'[data-znext="3"]','intro-4':'#zRun','intro-5':'[data-znext="5"]',
            'course':'#findChapter','1':'#introquiz','c12':'#topic0','c12-2':'#sql','c25-4':'#predictRows','tasks':'#workSearch','3':'#sql','5':'#sql','c14-4':'#predictRows',
            'practice':'#mixCode','free':'#freeSet','functions':'#fnQ','cards':'#fView h1','dictionary':'#findWord'}
    for w,h in [(320,640),(390,820),(768,1024),(1440,900)]:
        pg.set_viewport_size({'width':w,'height':h})
        for dark in [False,True]:
            if pg.evaluate("document.documentElement.classList.contains('dark')")!=dark:
                pg.click('#theme')
            for route,sel in routes.items():
                go(route,sel)
                if route=='course':pg.fill('#findChapter','Как')
                size=pg.evaluate('[document.documentElement.scrollWidth,innerWidth]')
                require(size[0]<=size[1]+1,(route,w,dark,size))
                if route in ['intro-3','intro-5','home']:
                    require(pg.eval_on_selector('.sqlPlate:visible img','async im=>{await im.decode();return im.naturalWidth===1536}'),'Рисунок')
            print('Ширина',w,'тёмная' if dark else 'светлая',len(routes),'маршрутов, условия ширины выполнены')
        if w==320:
            pg.focus('#menubtn')
            pg.keyboard.press('Enter')
            pg.wait_for_selector('#panel[open] .drawer')
            pg.keyboard.press('Tab')
            pg.keyboard.press('Shift+Tab')
            pg.keyboard.press('Escape')
            pg.wait_for_selector('#panel',state='hidden')
            require(pg.evaluate("document.activeElement.id==='menubtn'"),'Фокус после меню')
    pg.reload()
    require(pg.evaluate("document.documentElement.classList.contains('dark')"),'Тема')
    go('home','#topCTA .go')
    pg.click('#sampleGo')
    require(pg.evaluate("document.activeElement===document.querySelector('#frontSwitch button')"),'Фокус примера')
    for i in range(4):
        pg.locator('#frontSwitch button').nth(i).click()
    pg.click('.sqlCover button')
    pg.click('#plateZoom')
    require(pg.is_visible('#platePaper.enlarged'),'Увеличение иллюстрации')
    pg.keyboard.press('Escape')
    pg.wait_for_selector('#plateViewer',state='hidden')
    go('intro-4','#zRun')
    pdf=pg.pdf(format='A4')
    require(pdf.startswith(b'%PDF') and len(pdf)>5000 and pg.locator('#printout .zPaper').count()==8,'Печать')
    print('Меню, клавиатура, пример, рисунок, печать 00',len(pdf),'байт')
    for n in range(2,26):
        for k in (['','-1'] if n<25 else ['','-4']):
            r=f'c{n:02d}'+k
            go(r,'#fContent h1')
            pg.wait_for_function("()=>document.querySelector('#fSelect')?.value===location.hash")
            require(pg.inner_text('#fContent h1').strip(),r)
    print('48 переходов к главам и первой практике, 02–25')

def help_test():
    go('c12','#topic0')
    pg.locator('#fContent button:text("Базыч")').first.click()
    text=clip('#ruleCopy','#ruleText')
    require(all(k in text for k in ['Базыч','предсказать','Опора','с нуля','другом']),text)
    pg.keyboard.press('Escape')
    go('c03-2','#sql')
    pg.click('#courseAI summary')
    pg.click('#aiPrep')
    require(pg.is_hidden('#aiText') and pg.is_hidden('#aiCopy'),'Запрос к ИИ до запуска')
    pg.fill('#sql','SELECT id, shop FROM receipts WHERE amount IS NULL AND id < 20')
    pg.click('#fRun')
    pg.wait_for_selector('#fResult .fRetry',timeout=110000)
    pg.click('#courseAI summary')
    pg.fill('#aiFocus','Почему пропала строка?')
    pg.click('#aiPrep')
    text=clip('#aiCopy','#aiText')
    require(all(k in text for k in ['Базье','Контроль 1','Почему пропала строка?','id < 20','Не выдавай','новую задачу','Опора']),text)
    require('8675309' not in text and 'baza-sql-full' not in text,'Посторонние данные в вопросе')
    pg.click('#aiUsed')
    wait(pg,'j.course?.ch[3]?.jobs[2]?.help===1')
    print('Базыч и Базье • ручное копирование, собственный SQL, первый неуспешный набор, пометка помощи')
    saved=backup(pg)
    pg.keyboard.press('Escape')
    restore(pg,saved)
    j=data(pg)['course']['ch']['3']['jobs']['2']
    require(j['help']==1 and j['log'][0]['sql'].endswith('id < 20') and not j['log'][0]['ok'],'История попытки и помощи')
    print('Копия с первой попыткой и помощью восстановлена')

with sync_playwright() as pw,TemporaryDirectory() as d:
    folder=Path(d)
    previous=old.joinpath('index.html').exists()
    swap(old if previous else root,folder)
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    print('Chromium',browser.version,digest)
    with site(folder/'index.html',False) as url:
        ctx=browser.new_context(viewport={'width':1440,'height':900},permissions=['clipboard-read','clipboard-write'])
        outside=[]
        ctx.on('request',lambda r:outside.append(r.url) if r.url.startswith(('http:','https:')) and not r.url.startswith(url) else None)
        pg=ctx.new_page()
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.set_default_timeout(75000)
        pg.goto(url+'#c12-2')
        pg.wait_for_function('!!navigator.serviceWorker.controller')
        if previous:
            require('3.1.1' in pg.inner_text('footer'),'Не та предыдущая версия')
            pg.fill('#sql','SELECT 8675309;')
            pg.evaluate('scrollTo(0,508)')
            pg.wait_for_timeout(300)
            legacy=backup(pg)
            require('sqlPosition' not in legacy,'Ожидалась старая копия')
            pg.keyboard.press('Escape')
            swap(root,folder)
            pg.evaluate("async()=>{const r=await navigator.serviceWorker.ready;await r.update()}")
            from time import monotonic
            deadline=monotonic()+90
            while not pg.evaluate("""async suffix=>{
              const r=await navigator.serviceWorker.ready, names=await caches.keys();
              return names.length===1&&names[0].endsWith(suffix)&&r.active?.state==='activated'&&!r.installing&&!r.waiting
            }""",cache):
                require(monotonic()<deadline,'Обновление не завершилось')
                pg.wait_for_timeout(120)
            pg.reload()
            pg.wait_for_function("document.querySelector('footer').textContent.includes('3.2.0')")
            require(pg.input_value('#sql')=='SELECT 8675309;' and pg.evaluate('scrollY')==508,'Локальное обновление')
            restore(pg,legacy)
            require(pg.url.endswith('#c12-2') and pg.input_value('#sql')=='SELECT 8675309;' and pg.evaluate('scrollY')==0,'Копия 3.1.1')
            print('Обновление на том же адресе с 3.1.1 сохранило y508. Импорт старой копии без координат открыл начало задания')
        else:
            print('Пропуск обновления, укажите второй аргумент с каталогом 3.1.1')
        screens()
        help_test()
        go('intro-4','#zRun')
        ctx.set_offline(True)
        pg.reload()
        pg.click('#zRun')
        pg.wait_for_selector('#zOutput tbody tr',timeout=110000)
        rows=pg.locator('#zOutput tbody tr').all_inner_texts()
        require(rows==['101\t150','102\t90','103\t150'],rows)
        keys=pg.evaluate('caches.keys()')
        require(len(keys)==1 and keys[0].endswith(cache),keys)
        print('Без сети после перезагрузки',keys,rows)
        require(not errors and not outside,(errors,outside))
        print('Ошибок страницы и внешних запросов нет. PASS')
        browser.close()
