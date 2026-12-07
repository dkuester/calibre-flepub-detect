"""
FXLDetect smoke tests — run via calibre-debug from repo root.

Usage:
    cd ~/GitHub/calibre-flepub-detect
    python3 tests/check_smoke.py
"""

import os, sys, tempfile, shutil, traceback

sys.path.insert(0, 'tests/..')
sys.path.insert(0, 'tests/../fxldetect')

passed = 0
failed = 0
errors = []

def check(label, cond, detail=''):
    global passed, failed
    if cond:
        passed += 1
        print(f'  OK  {label}')
    else:
        failed += 1
        errors.append(f'FAIL {label}: {detail}')
        print(f'FAIL  {label}: {detail}')


def test_localization():
    from fxldetect.localization import _
    t = _('FXL Scan')
    check('_() returns string', isinstance(t, str) and len(t) > 0)
    return True


def test_config():
    from fxldetect.config import get_config
    c = get_config()
    check('config.column_label exists', 'column_label' in c)
    check('config.column_name exists', 'column_name' in c)
    return True


def test_detection():
    from detection import check_fxl
    import zipfile, io
    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, 'w')
    z.writestr('content.opf', '<?xml version="1.0"?><package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="u"><metadata><dc:title>T</dc:title></metadata></package>')
    z.close()
    with tempfile.NamedTemporaryFile(suffix='.epub', delete=False) as f:
        f.write(buf.getvalue()); path = f.name
    r = check_fxl(path)
    os.unlink(path)
    check('check_fxl returns 3-tuple', len(r) == 3 and isinstance(r[0], bool))
    return True


def test_column_lifecycle():
    from calibre.library import db
    from calibre.ebooks.metadata.book.base import Metadata
    lib = tempfile.mkdtemp()
    d = db(lib)
    d.new_api.create_custom_column('test_fxl', 'Test FXL', 'bool', False)
    col = d.backend.conn.execute('SELECT id FROM custom_columns WHERE label=?', ('test_fxl',)).fetchone()
    check('column created in DB', col is not None)
    if col:
        bid = d.create_book_entry(Metadata('Test', ['A']))
        d.backend.conn.execute(f'INSERT INTO custom_column_{col[0]} (book, value) VALUES (?,?)', (bid, 1))
        row = d.backend.conn.execute(f'SELECT value FROM custom_column_{col[0]} WHERE book=?', (bid,)).fetchone()
        check('column write+read', row and row[0] == 1)
    d.close()
    shutil.rmtree(lib)
    return True


def test_backward_compat():
    from calibre.library import db
    from fxldetect.config import get_config
    lib = tempfile.mkdtemp()
    d = db(lib)
    d.backend.conn.execute("INSERT INTO custom_columns (label, name, datatype, normalized) VALUES ('fixed_layout', 'Fixed Layout', 'bool', 0)")
    cid = d.backend.conn.execute("SELECT id FROM custom_columns WHERE label='fixed_layout'").fetchone()[0]
    d.backend.conn.execute(f'CREATE TABLE custom_column_{cid} (id INTEGER PRIMARY KEY, book INTEGER NOT NULL, value INTEGER NOT NULL DEFAULT 0)')
    cfg = get_config()
    row_fxl = d.backend.conn.execute(
        'SELECT id FROM custom_columns WHERE label = ?',
        ('fxl',)
    ).fetchone()
    check('new column #fxl not found', row_fxl is None,
          f'got {row_fxl[0] if row_fxl else None}')
    row_old = d.backend.conn.execute(
        'SELECT id FROM custom_columns WHERE label = ?',
        ('fixed_layout',)
    ).fetchone()
    check('old #fixed_layout found', row_old is not None)
    d.close(); shutil.rmtree(lib)
    return True


def test_action_imports():
    """Verify that action.py and __init__.py can be imported without ImportError.

    This catches missing Calibre API functions (like get_icons) or wrong
    import paths before the plugin is activated in Calibre.
    """
    # Test 1: action.py — simulate Calibre's ZIP import path
    import importlib
    import sys as _sys
    _sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fxldetect'))

    try:
        import action as _action
        check('action.py imports without ImportError', True)
    except ImportError as e:
        check('action.py imports without ImportError', False, str(e))
    except Exception as e:
        check('action.py imports without ImportError', False,
              f'{type(e).__name__}: {e}')

    # Test 2: _load_icon() — must not crash
    try:
        from fxldetect import _load_icon
        check('_load_icon exists', callable(_load_icon))
    except ImportError as e:
        check('_load_icon exists', False, str(e))


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    try:
        import calibre.constants as c
        print(f'Calibre: {c.__version__}')
    except Exception:
        print('Calibre: not found (run via calibre-debug)')

    tests = [
        ('localization', test_localization),
        ('config API', test_config),
        ('detection', test_detection),
        ('column lifecycle', test_column_lifecycle),
        ('backward compat', test_backward_compat),
        ('action imports', test_action_imports),
    ]

    for name, func in tests:
        print(f'[{name}]')
        try:
            func()
        except Exception as e:
            failed += 1
            errors.append(f'CRASH {name}: {e}')
            print(f'CRASH {name}: {e}')
            traceback.print_exc()
        print()

    print(f'=== {passed} passed, {failed} failed ===')
    for e in errors:
        print(e)
    sys.exit(1 if failed else 0)