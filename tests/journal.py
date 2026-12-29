"""Навигация, версия 3.1.1, копии, мультивкладочность. Только одноразовые профили."""
import hashlib
import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from first import site

KEY = 'baza-sql-full-01'
root = Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parents[1]).resolve()
errors = []

def check(ok, msg):
    if not ok:
        raise AssertionError(msg)

def profile(start='home', ctx=None, w=1440, h=900):
    ctx = ctx or browser.new_context(viewport={'width': w, 'height': h})
    g = ctx.new_page()
    g.set_default_timeout(60000)
    g.on('pageerror', lambda e: errors.append(str(e)))
    g.goto(url+'#'+start)
    return g

def go(g, h):
    g.evaluate('h=>location.hash=h',h)
    g.wait_for_timeout(125)
    g.wait_for_function('h=>location.hash==="#"+h',arg=h)

def data(g):
    return g.evaluate('k=>JSON.parse(localStorage.getItem(k))',KEY)

def wait(g, expr):
    g.wait_for_function("()=>{const j=JSON.parse(localStorage.getItem('"+KEY+"'));return j && ("+expr+")}",timeout=65000)

def journal(g):
    if not g.is_visible('#panel'):
        if g.is_visible('#log'):
            g.click('#log')
        else:
            g.click('#menubtn')
            g.click('#mLog')
    g.wait_for_selector('#download')

def backup(g):
    journal(g)
    with g.expect_download() as result:
        g.click('#download')
    return json.loads(result.value.path().read_bytes())

def restore(g,value,mode='ok'):
    journal(g)
    seen=[]
    def choose(dialog):
        seen.append(dialog.message)
        dialog.dismiss() if mode=='cancel' else dialog.accept()
    g.on('dialog',choose)
    g.set_input_files('#file',{'name':'progress.json','mimeType':'application/json',
                               'buffer':json.dumps(value).encode()})
    if mode=='bad':
        g.wait_for_selector('#stateMsg:text("Не удалось")',timeout=6000)
        check(not seen,'Запрошена замена при повреждённой копии')
    elif mode=='cancel':
        g.wait_for_timeout(300)
        check(seen,'Нет запроса подтверждения')
    else:
        g.wait_for_selector('#panel',state='hidden',timeout=10000)
        check(seen,'Замена без согласия')
        g.wait_for_timeout(180)
    g.remove_listener('dialog',choose)

def reset(g,scope,cancel=False):
    journal(g)
    g.click('#body [data-sql-reset]')
    g.select_option('#sqlResetScope','1' if scope!='1' else '2')
    g.check('#sqlResetAcknowledge')
    g.select_option('#sqlResetScope',scope)
    check(g.is_disabled('#sqlResetApply') and not g.is_checked('#sqlResetAcknowledge'),'Не снято подтверждение')
    if cancel:
        g.click('#sqlResetCancel')
    else:
        g.check('#sqlResetAcknowledge')
        g.click('#sqlResetApply')
        g.wait_for_selector('.sqlResetDone')

def nav():
    g=profile('intro-5')
    go(g,'home')
    check(g.get_attribute('#topCTA .go','href')=='#intro-5','00.5 не запомнена')
    g.click('#global a:text("Введение")')
    g.wait_for_selector('[data-znext="5"]')
    go(g,'course')
    titles=g.locator('.zContents .zIndex a').evaluate_all("a=>a.map(e=>e.children[1].textContent)")
    check(len(titles)==8,'Оглавление введения')
    for i,t in enumerate(titles,1):
        for phrase in (t,'00.'+str(i)):
            g.fill('#findChapter',phrase)
            check(g.get_attribute('#findHint a','href')=='#intro-'+str(i),phrase)
        g.fill('#findChapter',t)
        g.click('#findHint a')
        g.wait_for_selector(f'[data-znext="{i}"]')
        check(g.inner_text('.zArticle h1')==t,t)
        go(g,'course')
    g.fill('#findChapter','JOIN')
    check(g.locator('#chapterList .fLesson').count()>0,'JOIN')
    g.fill('#findChapter','инопланетянин123')
    check(not g.locator('#findHint a,#chapterList .fLesson').count(),'Пустой поиск')
    go(g,'home')
    g.reload()
    check(g.get_attribute('#topCTA .go','href')=='#intro-5','Поиск сдвинул закладку')
    g.set_viewport_size({'width':320,'height':640})
    g.click('#menubtn')
    g.click('#panel a:text("Введение")')
    g.wait_for_selector('[data-znext="5"]')
    go(g,'intro-3')
    g.click('#zHere')
    go(g,'home')
    check(g.get_attribute('#topCTA .go','href')=='#intro-3','Явная смена закладки')
    check(data(g) is None,'Чтение создало попытку')
    print('SQL-01,03 • 8 названий, 8 номеров, JOIN, пустая выдача, возвращение на 00.5, выбор 00.3, меню 320')
    g.context.close()

def positions():
    g=profile('intro-5')
    g.click('[data-zanswer="1"]')
    wait(g,"j.introduction?.answers[5]===1")
    go(g,'c12-2')
    g.fill('#sql','SELECT 8675309;')
    wait(g,"j.course?.ch[12]?.jobs[2]?.sql==='SELECT 8675309;'")
    g.evaluate("scrollTo(0,508)")
    g.wait_for_timeout(180)
    check(g.evaluate('scrollY')==508,'Исходная высота')
    go(g,'home')
    g.click('#topCTA .go')
    g.wait_for_selector('#fContent #sql')
    check(g.evaluate('scrollY')==508,'Продолжение с главной')
    value=backup(g)
    p=value['sqlPosition']
    check(p['route']=='c12-2' and p['y']==508 and p['index']>=0,'Позиция в файле')
    restore(g,value)
    check(g.evaluate('scrollY')==508 and g.input_value('#sql')=='SELECT 8675309;','Восстановление поверх своей записи')
    print('SQL-02 • y508 до и после восстановления в том же профиле',p)
    # Одинаковая координата на разных макетах может приходиться на разные блоки.
    # Зафиксировать две реальные закладки — у начала данных и у поля ввода.
    g.evaluate("scrollBy(0,document.querySelector('#sql').getBoundingClientRect().top-114)")
    g.wait_for_timeout(280)
    editor_pos=g.locator('#sql').bounding_box()['y']
    editor_copy=backup(g)
    ep=editor_copy['sqlPosition']
    check(abs(ep['off']-editor_pos)<3 and ep['index']!=p['index'],('Закладка редактора',editor_pos,ep))
    g.context.close()
    g=profile()
    g.click('#theme')
    g.evaluate("localStorage.setItem('other-course','untouched')")
    restore(g,value)
    check(g.evaluate('scrollY')==508 and g.input_value('#sql')=='SELECT 8675309;','Новый профиль')
    go(g,'home')
    g.reload()
    check(g.get_attribute('#topCTA .go','href')=='#c12-2','Потерян путь')
    g.click('#topCTA .go')
    g.wait_for_selector('#fContent #sql')
    check(g.evaluate('scrollY')==508,'Позиция при перезагрузке')
    prev=data(g)
    restore(g,value,'cancel')
    check(data(g)==prev,'Отмена импорта')
    for bad in [{},dict(value,sqlPosition=dict(p,y=-1)),dict(value,sqlPosition=dict(p,route='c03')),
                dict(value,sqlPosition=dict(p,v=7)),dict(value,sqlPosition=dict(p,tables=[['x',1]])),
                dict(value,sqlBookmark={'page':9,'y':0}),dict(value,course=dict(value['course'],last='c25-1'))]:
        g.evaluate("document.querySelector('#stateMsg').textContent=''")
        restore(g,bad,'bad')
        check(data(g)==prev,'Повреждённая копия заменила данные')
    reset(g,'12',True)
    check(data(g)==prev,'Отмена сброса')
    reset(g,'intro')
    check(not data(g).get('introduction') and data(g)['course']['ch']==prev['course']['ch'],'Изоляция введения')
    g.click('#topCTA .go')
    g.wait_for_selector('#fContent #sql')
    check(g.evaluate('scrollY')==508,'Сброс 00 сдвинул главу 12')
    restore(g,value)
    reset(g,'12')
    check(not data(g)['course']['ch'].get('12') and data(g)['introduction']==value['introduction'],'Изоляция главы')
    restore(g,value)
    reset(g,'all')
    g.reload()
    check(g.get_attribute('#topCTA .go','href')=='#intro-1','Заново вернулась запись')
    check(g.evaluate("document.documentElement.classList.contains('dark')&&localStorage['other-course']==='untouched'"),'Изменены тема или чужая запись')
    print('П09 • чистый профиль и reload y508, 7 повреждений, отмена импорта/сброса, смена области, сброс 00/12/всего, сохранены тема и чужая запись')
    g.context.close()
    g=profile(w=390,h=780)
    restore(g,value)
    source=g.locator('#fContent .fSource').bounding_box()['y']
    top=g.locator('.siteHeader').bounding_box()['height']+12
    check(abs(source-max(p['off'],top))<3 and g.input_value('#sql')=='SELECT 8675309;',('Изменение ширины · данные',source,top,p))
    print('SQL-02 • 1440 → 390, данные, поправка на шапку',p['off'],'→',source)
    restore(g,editor_copy)
    y=g.locator('#sql').bounding_box()['y']
    check(abs(y-ep['off'])<3 and g.input_value('#sql')=='SELECT 8675309;',('Изменение ширины · редактор',y,ep))
    print('SQL-02 • 1440 → 390, верх редактора',ep['off'],'→',y)
    g.context.close()
    return value

def tabs(value):
    a=profile('intro-1')
    b=profile('intro-2',a.context)
    for h in ['c03','practice','free','functions','c12-2','cards','dictionary','2','intro-4']:
        go(b,h)
    b.click('#theme')
    check(not a.inner_text('#warning') and data(a) is None,'Пассивная вкладка остановила запись')
    a.click('[data-zanswer="1"]')
    wait(a,"j.introduction?.answers[1]===1")
    b.click('[data-zanswer="0"]')
    wait(a,"j.introduction?.answers[1]===1 && j.introduction?.answers[4]===0")
    check(not b.inner_text('#warning'),'Конфликт разных ответов')
    print('SQL-04 • A 00.1, B 00.2 и 9 маршрутов, тема, независимые ответы',data(a)['introduction'])
    a.context.close()
    for same in [False,True]:
        a=profile('c12-2')
        b=profile('c12-2' if same else 'c12-4',a.context)
        a.fill('#sql','SELECT 101;')
        wait(a,"j.course?.ch[12]?.jobs[2]?.sql==='SELECT 101;'")
        b.fill('#sql','SELECT 202;')
        if same:
            b.wait_for_selector('#warning')
            check(backup(b)['course']['ch']['12']['jobs']['2']['sql']=='SELECT 202;','Черновик конфликта не выгружается')
            check(data(a)['course']['ch']['12']['jobs']['2']['sql']=='SELECT 101;','Затёрта первая вкладка')
        else:
            wait(a,"j.course?.ch[12]?.jobs[4]?.sql==='SELECT 202;'")
            a.fill('#sql','SELECT 303;')
            wait(b,"j.course?.ch[12]?.jobs[2]?.sql==='SELECT 303;' && j.course.ch[12].jobs[4]?.sql==='SELECT 202;'")
            j=backup(a)['course']['ch']['12']['jobs']
            check(j['2']['sql']=='SELECT 303;' and j['4']['sql']=='SELECT 202;','Объединение в копии')
        print('SQL-04 •', 'одна запись, конфликт и аварийный экспорт' if same else 'разные задачи одной главы, изменения A → B → A')
        a.context.close()
    for mode in ['all','12','restore']:
        a=profile('c12-2')
        a.fill('#sql','SELECT 404;')
        wait(a,"j.course?.ch[12]?.jobs[2]?.sql==='SELECT 404;'")
        b=profile('home',a.context)
        if mode=='restore':restore(b,value)
        else:reset(b,mode)
        after=data(b)
        a.fill('#sql','SELECT 505;')
        a.wait_for_selector('#warning')
        go(a,'intro-6')
        check(data(b)==after,'Старая вкладка после '+mode)
        print('П08–09 • старая вкладка заблокирована после',mode)
        a.context.close()

def denied():
    g=profile('c12-2')
    g.fill('#sql','SELECT 111;')
    wait(g,"j.course?.ch[12]?.jobs[2]?.sql==='SELECT 111;'")
    prev=data(g)
    g.evaluate("""()=>{const orig=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){if(k==='baza-sql-full-01')throw new DOMException('quota','QuotaExceededError');return orig.call(this,k,v)}}""")
    journal(g)
    g.click('#body [data-sql-reset]')
    g.select_option('#sqlResetScope','all')
    g.check('#sqlResetAcknowledge')
    g.click('#sqlResetApply')
    g.wait_for_selector('#sqlResetMessage:text("не удалось")')
    check(data(g)==prev,'Отказ записи при сбросе')
    g.click('#sqlResetCancel')
    g.fill('#sql','SELECT 222;')
    g.wait_for_selector('#warning')
    check(data(g)==prev and backup(g)['course']['ch']['12']['jobs']['2']['sql']=='SELECT 222;','Отказ записи и выгрузка черновика')
    print('П08 • искусственный отказ записи при сбросе и вводе, журнал не затёрт, черновик выгружен')
    g.context.close()

if __name__=='__main__':
    with sync_playwright() as pw,site(root/'index.html',False) as url:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
        print('Chromium',browser.version,'HTML',hashlib.sha256((root/'index.html').read_bytes()).hexdigest())
        nav()
        value=positions()
        tabs(value)
        denied()
        check(not errors,errors)
        browser.close()
        print('PASS')
