"""Реальные браузерные прогоны знакомства. Вызов из каталога учебника.
python3 tests/tour.py [--file] [--shots /путь] [--width 320 1440]
Нужны Playwright, Chromium и tests/first.py. Профили временные.
"""
from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
from os import getenv
from playwright.sync_api import sync_playwright
from first import site

def check(ok,msg):
    if not ok:
        raise AssertionError(msg)

def inspect(page):
    return page.evaluate('''()=>({local:{...localStorage},session:{...sessionStorage},
    url:location.href,history:history.length,editor:document.querySelector('#sql')?.value})''')

def test(page,url,w,dark,shots):
    errors=[]
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    page.add_init_script("""(()=>{
      if(top===window)window.actualWrites=[];
      for(const name of ['setItem','removeItem','clear']){
        const orig=Storage.prototype[name];
        Storage.prototype[name]=function(...args){
          if(top.document.getElementById('sqlTour')?.open)top.actualWrites.push([name,args[0]]);
          return orig.apply(this,args);
        }
      }
    })()""")
    page.set_default_timeout(115000)
    page.goto(url)
    page.wait_for_selector('[data-tour-start]:visible')
    start=page.locator('[data-tour-start]:visible').first
    next_button=page.locator('#sqlTour .tourNext')
    quit_button=page.locator('#sqlTour .tourQuit')
    def shown(i):
        page.wait_for_selector('#sqlTour[data-step="'+str(i)+'"] .tourSpot:visible')
        geometry=page.evaluate("""()=>{const b=document.querySelector('#sqlTour');
        const rect=s=>b.querySelector(s).getBoundingClientRect();
        const r=rect('.tourSpot'),scr=rect('.tourScreen'),menu=rect('.tourCard'),n=rect('.tourNext');
        const doc=b.querySelector('iframe').contentDocument;
        return [r.width>15&&r.height>15&&r.x>=0&&r.right<=innerWidth+1&&r.y>=0&&r.bottom<=scr.bottom+1,
        n.bottom<=innerHeight+1&&menu.top>=scr.bottom-1,doc.documentElement.scrollWidth<=innerWidth+1,
        doc.documentElement.classList.contains('dark')===document.documentElement.classList.contains('dark'),
        b.scrollWidth<=innerWidth+1,
        ![...doc.querySelectorAll('textarea')].some(a=>a.value.includes('tour_draft_92'))]}""")
        check(all(geometry),f'Шаг {i}, ширина {w}, геометрия/тема/изоляция {geometry}')
    def closed(before):
        page.wait_for_selector('#sqlTour',state='detached')
        check(inspect(page)==before,'Изменён журнал, маршрут, редактор или история')
        check(page.evaluate('!actualWrites.length'),'Была запись в физическое хранилище')
    clean=inspect(page)
    start.click()
    shown(1)
    page.keyboard.press('Tab')
    check(quit_button.evaluate('e=>e===document.activeElement'),'Не виден пропуск по Tab')
    page.keyboard.press('Enter')
    closed(clean)
    print(w,'пропуск без записи, Tab/Enter',flush=True)
    page.evaluate("location.hash='3'")
    page.fill('#sql','SELECT id FROM receipts -- tour_draft_92')
    page.wait_for_function("localStorage.getItem('baza-sql-full-01')?.includes('tour_draft_92')")
    page.evaluate("location.hash='home'")
    page.wait_for_selector('#homeView')
    page.locator('#guide:visible').first.click()
    help_start=page.locator('#panel[open] [data-tour-start]').first
    help_start.wait_for()
    before=inspect(page)
    help_start.click()
    shown(1)
    page.locator('.tourSpot').click()
    shown(2)
    page.locator('.tourPrev').click()
    shown(1)
    page.keyboard.press('Escape')
    closed(before)
    print(w,'повтор из помощи, назад, Escape, черновик сохранён',flush=True)
    if url.startswith('http'):
        page.context.set_offline(True)
    start.click()
    shown(1)
    for i in range(2,10):
        next_button.click()
        if i==8:
            page.wait_for_function("""()=>document.querySelector('#sqlTour').dataset.step==='8'||
             !document.querySelector('.tourNext').disabled""")
            check(page.get_attribute('#sqlTour','data-step')=='8',page.inner_text('.tourText'))
        shown(i)
        if i==8:
            rows=page.frame_locator('#sqlTour iframe').locator('#cellGrid tbody tr').all_inner_texts()
            check(sorted(' '.join(r.split()) for r in rows)==['101 150','102 90','103 150'],str(rows))
            page.locator('.tourAnswer[aria-label^="Чек 101, id"]').click()
            check('номер чека' in page.frame_locator('#sqlTour iframe').locator('#clue').inner_text(),'Не разобран ошибочный щелчок')
            page.locator('.tourAnswer[aria-label^="Чек 101, amount"]').click()
            check('Верно.' in page.frame_locator('#sqlTour iframe').locator('#clue').inner_text(),'Не принято исправление')
            print(w,'PostgreSQL, результат',rows,'исправление пройдено',flush=True)
        if shots and i in (1,3,4,5,6,8):
            page.screenshot(path=str(shots/f'tour-{w}-{i}.png'))
    next_button.click()
    closed(before)
    page.evaluate("location.hash='3'")
    page.wait_for_selector('#sql')
    check('tour_draft_92' in page.input_value('#sql'),'Не вернулся текст')
    check(not errors,str(errors))
    print('PASS',w,'dark' if dark else 'light','9 шагов, 0 записей, сохранены адрес, история, черновик',flush=True)

if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('--file',action='store_true')
    parser.add_argument('--shots',type=Path)
    parser.add_argument('--width',nargs='+',type=int,default=[320,1440])
    parser.add_argument('--root',type=Path,default=Path('.'))
    args=parser.parse_args()
    if args.shots: args.shots.mkdir(parents=True,exist_ok=True)
    path=(args.root/'index.html').resolve()
    with site(path,args.file) as url,sync_playwright() as p:
        browser=p.chromium.launch(executable_path=getenv('CHROMIUM') or None)
        print(browser.version,sha256(path.read_bytes()).hexdigest(),'file' if args.file else 'HTTP → offline',flush=True)
        for w in args.width:
            dark=w in (320,768)
            c=browser.new_context(viewport={'width':w,'height':{320:640,390:844,768:1024}.get(w,900)},
                                  color_scheme='dark' if dark else 'light')
            test(c.new_page(),url,w,dark,args.shots)
            c.close()
        browser.close()
