"""Проверка реальной PostgreSQL в Chromium без сети и пользовательского профиля.

python3 tests/sql.py [папка_с_index] [--full]
CHROMIUM — необязательный путь к исполняемому файлу Chromium.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from playwright.sync_api import sync_playwright


def require(value, message):
    if not value:
        raise AssertionError(message)


def open_step(page, route):
    page.evaluate("route => { location.hash = route }", route)
    page.wait_for_function("() => document.querySelector('#fSelect')?.value === location.hash")


def check(page, label, sql, good, reason='', *, transfer=False):
    area, button, box, passed, failed = (
        ('#transferSQL', '#transferRun', '#transferResult', '.fGood', '.fWarn')
        if transfer else ('#sql', '#fRun', '#fResult', '.fPass', '.fRetry')
    )
    page.fill(area, sql)
    page.click(button)
    page.wait_for_selector(f'{box} {passed}, {box} {failed}', timeout=100_000)
    verdict = page.locator(box)
    ok = verdict.locator(passed).count() == 1
    detail = verdict.locator(passed if ok else failed)
    if transfer:
        message = detail.inner_text()
    else:
        message = ' | '.join(detail.locator(s).first.inner_text() for s in ('.eye', 'h3', 'p'))
        require(page.evaluate("document.activeElement.id") == 'fResult', 'Нет фокуса на результате')
    print(page.evaluate("location.hash"), label, message, flush=True)
    require(ok == good, f'{label} — неверный вердикт\n{sql}\n{message}')
    require(reason.lower() in message.lower(), f'Ожидалось «{reason}», получено «{message}»')
    if ok and not transfer:
        hit = re.search(r'(\d+) из (\d+)', message.lower())
        require(hit and hit[1] == hit[2] and int(hit[1]) >= 5, 'Не все наборы пройдены')
        return int(hit[1])


MISSING = 'SELECT id, shop FROM receipts WHERE amount IS NOT DISTINCT FROM NULL'
RANGE = """SELECT id, amount FROM receipts WHERE (shop='Центр' OR shop='Север')
           AND 150 <= amount AND amount <= 200"""
GROUP = """SELECT shop, SUM(qty) AS units, SUM(price * qty) AS revenue FROM sales
           WHERE day BETWEEN DATE '2026-04-01' AND DATE '2026-04-30'
           GROUP BY 1 ORDER BY 1"""
LEFT = """WITH totals AS (SELECT shop_id, COUNT(*) n, SUM(amount) rub FROM sales GROUP BY shop_id)
          SELECT s.id shop_id, title, COALESCE(n,0) sales_n, COALESCE(rub,0) revenue
          FROM shops s LEFT JOIN totals t ON s.id=t.shop_id"""
MANY = """SELECT shop_id, product_id, SUM(sold) sold_qty, SUM(got) received_qty, SUM(got-sold) net_qty
          FROM (SELECT shop_id, product_id, qty sold, 0 got FROM sales
                UNION ALL SELECT shop_id, product_id, 0, qty FROM deliveries) m GROUP BY 1,2"""
LATE = """SELECT s.id shop, COUNT(*) FILTER (WHERE delay>15) late_n FROM stores s
          LEFT JOIN shipments a ON a.shop_id=s.id GROUP BY s.id"""


def interactive(page):
    open_step(page, 'c03-2')
    page.fill('#sql', '  ')
    page.click('#fRun')
    require('Введите запрос' in page.inner_text('#fBusy') and not page.inner_text('#fResult'),
            'Пустой запрос получил вердикт')
    require(not page.locator('#fSolve').count(), 'Готовый ответ до попытки')
    page.fill('#sql', 'SELECT version() AS engine, 1 + 2 AS total')
    page.click('#fPlay')
    page.wait_for_selector('#fPlayResult table', timeout=100_000)
    proof = page.inner_text('#fPlayResult table')
    print('Выполнено без зачёта', proof)
    require('PostgreSQL' in proof and page.locator('#fPlayResult td').last.inner_text() == '3'
            and not page.inner_text('#fResult'), 'Неверен свободный запуск')
    check(page, 'незавершённый запрос', 'SELECT id, shop FROM', False, 'синтаксис')
    require('42601' in page.text_content('#fResult'), 'Нет кода ошибки PostgreSQL')
    page.click('#toEdit')
    require(page.evaluate('document.activeElement.id') == 'sql', 'Фокус не вернулся в редактор')
    check(page, '= NULL', 'SELECT id, shop FROM receipts WHERE amount = NULL', False, 'строк')
    check(page, '0 не равен NULL', 'SELECT id, shop FROM receipts WHERE coalesce(amount,0)=0', False, 'Б ·')
    check(page, 'подгонка под А', 'SELECT id, shop FROM receipts WHERE id=5', False, 'Б ·')
    check(page, 'подгонка под А–Г', MISSING + ' AND id < 20', False, 'Контроль 1')
    check(page, 'эквивалент IS NULL', MISSING, True)
    open_step(page, 'c03-4')
    require(page.input_value('#sql') == '', 'Редактор самостоятельной задачи уже заполнен')
    page.fill('#sql', RANGE)
    page.click('#fRun')
    require(page.evaluate('document.activeElement.id') == 'predictRows' and not page.inner_text('#fResult'),
            'Отсутствие прогноза не остановило запуск')
    page.fill('#predictRows', '2')
    for cut in ('150 <=', '<= 200'):
        check(page, 'исключена граница ' + cut, RANGE.replace(cut, cut.replace('=', '')), False, 'А ·')
    check(page, 'интервал без BETWEEN', RANGE, True)
    require(page.is_editable('#predictRows') is False, 'Изменяемый прогноз после запуска')
    open_step(page, 'c07-2')
    check(page, 'пустая таблица', '''SELECT COALESCE(SUM(qty),0) units,
          COUNT(*) FILTER (WHERE price IS NULL) AS missing_prices FROM sales''', False, 'Г ·')
    check(page, 'FILTER вместо разности', '''SELECT SUM(qty) units,
          COUNT(*) FILTER (WHERE price IS NULL) AS missing_prices FROM sales''', True)
    open_step(page, 'c08-2')
    check(page, 'апрель другого года', GROUP.replace("day BETWEEN DATE '2026-04-01' AND DATE '2026-04-30'",
          'EXTRACT(MONTH FROM day)=4'), False, 'Б ·')
    check(page, 'лишний ключ в группе', GROUP.replace('GROUP BY 1', 'GROUP BY 1,day'), False)
    check(page, 'сортировка в комментарии', GROUP.replace('ORDER BY 1', '/* ORDER BY 1 */'), False)
    check(page, 'группировка и месяц', GROUP, True)
    open_step(page, 'c12-4')
    page.fill('#predictRows', '3')
    check(page, 'потеря магазина', LEFT.replace('LEFT JOIN', 'JOIN'), False)
    check(page, 'сумма с пропуском', LEFT.replace('COUNT(*)', 'COUNT(amount)'), False, 'Б ·')
    check(page, 'одинаковые суммы разных операций', LEFT.replace('SUM(amount)', 'SUM(DISTINCT amount)'), False, 'Б ·')
    check(page, 'предварительная агрегация', LEFT, True)
    open_step(page, 'c14-4')
    page.fill('#predictRows', '4')
    check(page, 'размножение 2×2', '''SELECT shop_id, product_id, COALESCE(SUM(a.qty),0) sold_qty,
          COALESCE(SUM(b.qty),0) received_qty, COALESCE(SUM(b.qty),0)-COALESCE(SUM(a.qty),0) net_qty
          FROM sales a FULL JOIN deliveries b USING (shop_id, product_id) GROUP BY 1,2''', False, 'А ·')
    check(page, 'потеря повторов', MANY.replace('UNION ALL', 'UNION'), False, 'Б ·')
    check(page, 'два журнала через UNION ALL', MANY, True)
    open_step(page, 'c12-6')
    if not page.is_visible('#transferSQL'):
        page.click('#transferArea > summary')
    require(page.input_value('#transferSQL') == '', 'Новая задача уже содержит ответ')
    check(page, 'порог задержки', LATE.replace('>15', '>=15'), False, 'А ·', transfer=True)
    check(page, 'перенос на отправки', LATE, True, 'наборах · 5', transfer=True)


def independent(page):
    # Собственные таблицы и ожидаемые строки. Без чтения эталонов и без замены вердикта интерфейса.
    def table(name, cols, rows):
        return dict(name=name, cols=cols, rows=rows, extra=[])

    def execute(sql, tables, expected, mismatch=False):
        rows = page.evaluate('''async ({sql,tables}) => {
            const run = await window.runLessonSQL({multi:tables,sets:[0]}, sql);
            const r=run.results[0];
            if (run.technical || r?.error || !r || r.n !== r.rows.length) throw Error(JSON.stringify(run));
            return r.rows
        }''', dict(sql=sql, tables=tables))
        print('Независимые данные', 'контрпример' if mismatch else 'эквивалент', rows)
        require((sorted(rows) != sorted(expected)) == mismatch, f'{sql}\nПолучено {rows}, ожидалось {expected}')

    receipts = [table('receipts', 'id int, shop text, amount numeric', [
        [801, 'Север', 150], [802, 'Центр', 149.99], [803, 'Центр', 200], [804, 'Север', 200.01],
        [805, 'Юг', 190], [806, 'Север', None], [807, 'Центр', 0], [808, 'Север', 150]])]
    execute(MISSING, receipts, [[806, 'Север']])
    execute(RANGE, receipts, [[801, '150'], [803, '200'], [808, '150']])
    monthly = [table('sales', 'shop int, day date, qty int, price numeric', [
        [90, '2026-04-01', 2, 7], [90, '2026-04-30', 2, 7], [90, '2026-05-01', 1, 50],
        [19, '2025-04-18', 1, 100], [19, '2026-04-15', 3, 3.25]])]
    execute(GROUP, monthly, [[19, '3', '9.75'], [90, '4', '28']])
    stores = [table('shops', 'id int, title text', [[91, 'А'], [92, 'А'], [93, 'Б']]),
              table('sales', 'shop_id int, amount numeric', [[91, 25], [91, 25], [91, None],
                                                            [92, None], [94, 101], [None, 100]])]
    expected = [[91, 'А', '3', '50'], [92, 'А', '1', '0'], [93, 'Б', '0', '0']]
    execute(LEFT, stores, expected)
    execute(LEFT.replace('SUM(amount)', 'SUM(DISTINCT amount)'), stores, expected, True)
    cols = 'shop_id int, product_id int, qty int'
    stock = [table('sales', cols, [[73, 81, 2], [73, 81, 2], [74, 81, 6]]),
             table('deliveries', cols, [[73, 81, 3], [73, 81, 3], [73, 81, 5], [73, 82, 1]])]
    expected = [[73, 81, '4', '11', '7'], [74, 81, '6', '0', '-6'], [73, 82, '0', '1', '1']]
    execute(MANY, stock, expected)
    execute(MANY.replace('UNION ALL', 'UNION'), stock, expected, True)


def full(page, html):
    # Проверка согласованности встроенных SQL и ключей, а не самостоятельности ученика.
    chapters, _ = json.JSONDecoder().raw_decode(html.split('const chapters=', 1)[1])
    total = runs = 0
    for chapter, data in chapters.items():
        for index, task in enumerate(data['tasks'], 1):
            step = 4 if chapter == '25' else index
            open_step(page, f'c{int(chapter):02d}-{step}')
            if step == 3:
                page.click('#testBug')
                page.wait_for_selector('#bugOut table')
                page.fill('#bugReason', 'Синтетический прогон встроенного эталона. ' + task['bug'])
                page.click('#fixBug')
            if step == 4:
                page.fill('#predictRows', str(task['ref'][0]['n']))
            runs += check(page, 'эталон', task['sql'], True)
            total += 1
    require(total == 116, f'Изменилось число эталонов — {total}')
    print('Эталоны', total, 'проверок по наборам', runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--full', action='store_true', help='Также выполнить все 116 эталонов глав 02–25')
    args = parser.parse_args()
    source = (args.root / 'index.html').resolve()
    data = source.read_bytes()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
        print('Chromium', browser.version, 'index.html SHA256', hashlib.sha256(data).hexdigest())
        for mode in (['выборка', 'эталоны'] if args.full else ['выборка']):
            context = browser.new_context()
            context.route(re.compile(r"^https?://"), lambda route: route.abort())
            page = context.new_page()
            page.set_default_timeout(110_000)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(source.as_uri())
            context.set_offline(True)
            require(page.evaluate('!navigator.onLine'), 'Браузер в сети')
            if mode == 'выборка':
                interactive(page)
                independent(page)
            else:
                full(page, data.decode())
            require(not errors, errors)
            context.close()
        browser.close()
    print('PASS')


if __name__ == '__main__':
    main()
