"""П12. Запуск из каталога сборки либо python3 sql-mutation.py ПУТЬ_К_СБОРКЕ."""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
source = (root / 'index.html').read_bytes()
print("Исходный index.html", hashlib.sha256(source).hexdigest(), flush=True)
mark = b"const extra=checks21[n+'-'+k]||[];"
if source.count(mark) != 1:
    raise RuntimeError('Не найдено однозначное место мутации')
with tempfile.TemporaryDirectory() as tmp:
    altered = source.replace(mark, b"const extra=[];")
    print("Временная копия без независимых проверок", hashlib.sha256(altered).hexdigest(), flush=True)
    Path(tmp, 'index.html').write_bytes(altered)
    run = subprocess.run([sys.executable, str(root / 'tests' / 'sql.py'), tmp],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(run.stdout.split('Traceback')[0])
    if run.returncode == 0 or "подгонка под А–Г — неверный вердикт" not in run.stdout:
        raise RuntimeError(run.stdout)
print("Обнаружен ложный зачёт на четырёх наборах. Тест отверг испорченную сборку, временная копия удалена.")
