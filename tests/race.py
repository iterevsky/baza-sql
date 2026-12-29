"""Выполнение настоящего SQL одновременно с действиями второй вкладки."""
import hashlib
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from first import require

p = Path(sys.argv[1] if len(sys.argv) > 1 else '.', 'index.html').resolve()
print('index.html', hashlib.sha256(p.read_bytes()).hexdigest())
url = p.as_uri()
query = 'SELECT id,shop FROM receipts WHERE amount IS NULL'
other = 'SELECT id FROM receipts'
expected = {
    'read': [query, query, None],
    'write': [query, query, other],
    'same': [None, other, None],
    'reset': [None, None, None]
}
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    for action in sys.argv[2:] or expected:
        ctx=b.new_context()
        ctx.set_default_timeout(100000)
        a=ctx.new_page()
        a.goto(url+'#c03-2')
        a.fill('#sql',query)
        a.wait_for_function("q=>JSON.parse(localStorage.getItem('baza-sql-full-01'))?.course.ch[3].jobs[2].sql===q",arg=query)
        btab=ctx.new_page()
        btab.goto(url+{'read':'#home','write':'#c12-2','same':'#c03-2','reset':'#home'}[action])
        if action=='reset':
            btab.locator('[data-sql-reset]:visible').first.click()
            btab.select_option('#sqlResetScope','3')
            btab.check('#sqlResetAcknowledge')
        a.click('#fRun')
        require(a.is_disabled('#fRun'),'Запрос не запущен')
        if action=='read':
            btab.evaluate("location.hash='intro-5'")
            btab.wait_for_selector('[data-znext="5"]')
        if action in ('same','write'):
            btab.fill('#sql',other)
            btab.wait_for_function("s=>localStorage['baza-sql-full-01'].includes(s)",arg=other)
        if action=='reset':
            btab.click('#sqlResetApply')
            btab.wait_for_selector('.sqlResetDone')
        require(a.is_disabled('#fRun'),'Вторая вкладка не успела выполнить действие до конца запроса')
        a.wait_for_selector('#fResult .fPass')
        if action in ('same','reset'):
            a.wait_for_selector('#warning')
        else:
            a.wait_for_function("()=>JSON.parse(localStorage['baza-sql-full-01']).course.ch[3].jobs[2].solved",timeout=10000)
        actual=a.evaluate("""()=>{const c=JSON.parse(localStorage['baza-sql-full-01']).course?.ch;
            return [c?.[3]?.jobs?.[2]?.solved, c?.[3]?.jobs?.[2]?.sql, c?.[12]?.jobs?.[2]?.sql]}""")
        print(action,a.inner_text('#fResult .eye'),actual,'конфликт',a.is_visible('#warning'),flush=True)
        require(actual==expected[action],(action,actual))
        require(a.is_visible('#warning')==(action in ('same','reset')),action)
        ctx.close()
    b.close()
print('PASS')
