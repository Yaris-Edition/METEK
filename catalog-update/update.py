"""Из корня проекта: python catalog-update/update.py [--undo]"""
from pathlib import Path
from hashlib import sha256
from shutil import copy2
import sys
MANIFEST = {'backend/catalog_routes.py': ['23717d24f1e79fa3399818b248f77d8a50c13288e1ddc14322e931b7edd67722', '36babf0cb1081635159cdbe4a0577e56a5f0268457fa9933d1dbd391e456d2ed'], 'backend/templates/catalog.html': ['48a8479ffee54e2fc379aca2c18e4a7b65f6369c6c26b0dad3aedc3eb2fd43fd', '7f114ed8288d0fc7cbdbf644023b04eebee53b635ff655020ed67251b86cdec5'], 'backend/templates/catalog_results.html': [None, '6491b239fba232b745746324a14f3a6fa44e1d95912a70d2fcaafb6d2fb5768f'], 'site/assets/catalog-nav.js': [None, '177c749e0eaa7956a6fd39a9dd75cfeead16eaeb5be9da10b2797e55d9da4c86'], 'backend/tests/test_sprint1_catalog.py': ['1baf57d220ebda775d6e77e9203b2494b7dd69b650d561365836391f9da7ce20', '1570b6126b39f85b196770fbcba94c3d34ea7f6fa7e23686f6e94ca02c2b13cc']}
source = Path(__file__).resolve().parent
root = Path.cwd()
backup = root / 'catalog-backup'
undo = sys.argv[1:] == ['--undo']
if sys.argv[1:] not in ([], ['--undo']) or not (root/'serve_local.py').is_file():
    sys.exit('Из корня metek-sochi выполните python catalog-update/update.py [--undo]')
def digest(path):
    return sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest() if path.is_file() else None
def check(path, expected):
    if path.is_symlink() or (path.exists() and not path.is_file()) or digest(path) != expected:
        sys.exit(f'Файл отличается или отсутствует: {path}. Обновление остановлено.')
if not undo and backup.exists():
    sys.exit('Папка catalog-backup уже существует. Сохраните её отдельно перед новой установкой.')
for name,(old,new) in MANIFEST.items():
    check(root/name, new if undo else old)
    if undo and old:
        check(backup/name,old)
    if not undo:
        check(source/'files'/name,new)
if not undo:
    backup.mkdir()
    for name,(old,new) in MANIFEST.items():
        if old:
            (backup/name).parent.mkdir(parents=True,exist_ok=True)
            copy2(root/name,backup/name)
def apply(restore):
    for name,(old,new) in MANIFEST.items():
        path=root/name
        if restore and not old:
            path.unlink(missing_ok=True)
        else:
            src=(backup if restore else source/'files')/name
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_name(path.name+'.metek-tmp')
            with tmp.open('xb') as out:
                out.write(src.read_bytes())
            tmp.replace(path)
try:
    apply(undo)
except OSError:
    apply(not undo)
    raise
print('Вернули исходный каталог.' if undo else 'Каталог обновлён. Резервная копия в catalog-backup.')
