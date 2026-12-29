"""Синтетический проход 00–01 и защита самостоятельной работы в 01 и 03.

python3 tests/first.py [папка_с_index] [--file]
CHROMIUM задаёт путь к Chromium. По умолчанию используется локальный HTTP.
Только для исходного SHA-256 версии 3.1.1 тест ожидает известные утечки.
"""
import argparse
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
from threading import Thread

from playwright.sync_api import sync_playwright


BASE = "4c4ffa065b4e2ca0740fda82223030909721095dac9a48597fae93117347a843"


def require(ok, message):
    if not ok:
        raise AssertionError(message)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def site(path, local_file):
    if local_file:
        yield path.as_uri()
        return
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=path.parent)) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            worker.join()


def start(page, url):
    page.goto(url)
    btn = page.locator("#topCTA .go")
    pos = btn.bounding_box()
    require("Начать самостоятельно" in btn.inner_text() and btn.get_attribute('href')=='#intro-1' and page.locator('#topCTA [data-tour-start]').is_visible() and pos and pos["y"] >= 0
            and pos["y"] + pos["height"] <= 640, "На первом экране нет начала")
    print("320×640, начало", pos, flush=True)
    btn.click()
    for i, answer in enumerate([1, 0, 2, 1, 0, 1, 0, 1], 1):
        page.wait_for_url(url + "#intro-" + str(i))
        advance = page.locator(f"[data-znext='{i}']")
        advance.wait_for()
        print("00." + str(i), page.inner_text(".zArticle h1"), flush=True)
        if i == 4:
            for col in ["id", "shop"]:
                page.click(f"[data-zpick='{col}']")
                page.click("#zRun")
                page.wait_for_selector("#zOutput tbody tr", timeout=110000)
                result = page.locator("#zOutput tbody tr").all_inner_texts()
                require(len(result) == 3 and sum("150" in line for line in result) == 2,
                        f"00.4 потерян повтор {result}")
                require(sum("Север" in line for line in result) == (2 if col == "shop" else 0),
                        f"00.4 неверный столбец {result}")
                print("00.4", col, result, flush=True)
        page.click(f"[data-zanswer='{1 if not answer else 0}']")
        require("Попробуйте ещё раз" in page.inner_text("#zFeedback"), "Нет реакции на ошибку")
        page.click(f"[data-zanswer='{answer}']")
        require("Верно." in page.inner_text("#zFeedback"), "Нет реакции на исправление")
        advance.click()
    page.wait_for_selector("#s1 h1")
    require(page.url.endswith("#1"), "Первый проход не привёл в главу 01")


def task(page, sql=None, ok=True):
    if sql is not None:
        page.fill("#sql", sql)
    page.click("#run")
    page.wait_for_selector("#verdict", timeout=110000)
    status = page.get_attribute("#verdict", "data-kind")
    print(page.inner_text("#lab .title"), status, page.inner_text("#verdict .feedbackLine"), flush=True)
    require((status == "ok") == ok, f"Ложный вердикт {status} — {sql}")


def pair(page, x, y):
    page.click(f"[data-pick='{x}']")
    page.click(f"[data-pick='{y}']")
    page.click("#checkIDs")
    require("Верно" in page.inner_text("#proofMsg"), "Не принята сверка пары")


def first(page):
    for name, i in [("grain", 1), ("need", 0)]:
        page.locator("#q" + name + " button").nth(i).click()
    page.click('#pager a.prime[href="#2"]')
    for col in ["id", "amount"]:
        page.click(f"[data-col='{col}']")
    require("Верно" in page.inner_text("#meaning"), "Не принят выбор столбцов")
    for name, i in [("role", 0), ("meaning", 1)]:
        page.locator("#q" + name + " button").nth(i).click()
    page.click('#pager a.prime[href="#3"]')
    task(page)
    page.click('#cellGrid [aria-label="Чек 101, amount 150"]')
    page.click("#nextTask")
    page.fill("#pf0", "2")
    task(page, "select shop, amount from receipts")
    require("Вы ожидали 2" in page.inner_text(".prediction"), "Ошибочный прогноз потерян")
    page.locator("#whyFinal button").nth(1).click()
    page.click('#wrapup a[href="#4"]')
    for n, answer, keyword in [("comma", 0, "запятой"), ("typo", 1, "amuont"), ("quotes", 0, "кавычках")]:
        page.wait_for_selector(f"[data-task='{n}'][aria-pressed='true']")
        require(not page.locator("#sql").is_editable(), "Образец редактируется до разбора")
        task(page, ok=False)
        require(not page.locator("#sql").is_editable(), "Пропущена диагностика")
        page.locator("#diagnose button").nth(answer).click()
        note = page.inner_text("#diagnose [role=status]")
        print("Разбор", note, flush=True)
        require(keyword in note and page.locator("#sql").is_editable(), "Нет разбора или правки")
        task(page, "SELECT id, amount FROM receipts")
        page.click("#nextTask")
    require(page.input_value("#sql") == "", "В редакторе ответ")
    task(page, "select amount, shop from receipts")
    pair(page, 101, 103)
    page.click('#wrapup a[href="#5"]')
    page.wait_for_selector("[data-task=ship][aria-pressed=true]")
    require(page.input_value("#sql") == "", "Новый запрос уже написан")
    page.fill("#pf0", "5")
    task(page, "SELECT DISTINCT product, boxes FROM deliveries", False)
    require("5 из 5" not in page.inner_text("#pager"), "Удаление дубля зачтено")
    task(page, "SELECT product, boxes FROM deliveries")
    pair(page, 21, 23)
    page.locator("#whyFinal button").nth(1).click()
    require("5 из 5" in page.inner_text("#pager"), "Не достигнуты 5/5")
    page.reload()
    page.wait_for_selector("#s5 .title")
    require("5 из 5" in page.inner_text("#pager"), "Потеряны 5/5 после перезагрузки")
    page.click('#pager a[href="#c02"]')
    page.wait_for_selector("#fContent #topic0")
    print("5/5, перезагрузка →", page.inner_text("#fContent h1"), flush=True)


def leaks(page, url, baseline):
    page.goto(url + "#5")
    page.wait_for_selector("#hint")
    for _ in range(4):
        hint = page.locator("#hint")
        if not hint.is_visible() or not hint.is_enabled():
            break
        hint.click()
    def shown():
        return "selectproduct,boxesfromdeliveries" in "".join(page.inner_text("#help").lower().split())
    require(not page.input_value("#sql"), "Проверка требует чистого редактора")
    print("Готовый SQL 01 до попытки", shown(), flush=True)
    require(shown() == baseline, "Проверить защиту решения 01")
    task(page, "select boxes, product from deliveries", False)
    if not shown():
        page.click("#hint")
    require(shown(), "После попытки недоступен полный разбор")
    task(page, "select product, boxes from deliveries")
    pair(page, 21, 23)
    page.locator("#whyFinal button").nth(1).click()
    require("Тренировка" in page.inner_text("#wrapup") and page.is_visible("#getNew"),
            "Задача с подсказкой зачтена самостоятельно")
    page.click("#getNew")
    require(not page.input_value("#sql") and not shown(), "Ответ перенесён на новый вариант")
    page.goto(url + "#intro-8")
    page.wait_for_selector("[data-znext='8']")
    require(page.get_attribute("[data-znext='8']", "href") == "#home"
            and page.is_visible(".zAdvance [data-preview]"), "Нет возврата без смены закладки")
    explains_return = "на главную" in page.inner_text(".zArticle h2 + p").lower()
    print("00.8 сообщает о возврате на главную", explains_return, flush=True)
    require(explains_return != baseline, "Сверить инструкцию 00.8 для продолжающего")
    page.goto(url + "#c03-6")
    page.click("#transferArea > summary")
    require(not page.input_value("#transferSQL"), "В новой задаче уже есть SQL")
    def predicate():
        return bool(re.search(r"zone\s+IN\s*\(", page.inner_text("#transferArea"), re.I))
    print("Готовый предикат 03 до попытки", predicate(), flush=True)
    require(predicate() == baseline, "Проверить защиту решения 03")
    page.fill("#transferSQL", "select id, temp from readings where temp>5")
    page.click("#transferRun")
    page.wait_for_selector("#transferResult .fWarn", timeout=110000)
    require(predicate() == baseline, "Ответ показан после неудачного запуска")
    page.fill("#transferSQL", "select id, temp from readings where zone in ('А','Б') and (temp>5 or temp is null)")
    page.click("#transferRun")
    page.wait_for_selector("#transferResult .fGood", timeout=110000)
    require(predicate(), "Разбор условия потерян после решения")
    print("Проверка температур", page.inner_text("#transferResult .fGood"), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--file", action="store_true", help="Открыть index.html напрямую без сети")
    args = parser.parse_args()
    path = (args.root / "index.html").resolve()
    digest = sha256(path.read_bytes()).hexdigest()
    with site(path, args.file) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        print("Chromium", browser.version, "SHA256", digest, "file" if args.file else "HTTP", flush=True)
        for run in ["маршрут", "подсказки"]:
            context = browser.new_context(viewport={"width": 320, "height": 640}, offline=args.file)
            page = context.new_page()
            page.set_default_timeout(15000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            if run == "маршрут":
                start(page, url)
                first(page)
            else:
                leaks(page, url, digest == BASE)
            require(not errors, errors)
            context.close()
        browser.close()
    print("Воспроизведены исходные утечки 01 и 03" if digest == BASE else "PASS")


if __name__ == "__main__":
    main()
