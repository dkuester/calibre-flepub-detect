"""
Smoke tests for FXLDetect Calibre plugin.

Tests all Calibre API calls the plugin uses, run via calibre-debug.
Catches API incompatibilities (wrong method names, wrong signatures)
that static analysis can't find.

Usage:
    calibre-debug tests/check_smoke.py
"""

import os
import shutil
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fxldetect'))

from calibre.ebooks.metadata.book.base import Metadata

from detection import check_fxl

passed = 0
failed = 0
errors = []


def check(label, condition, detail=''):
    global passed, failed
    if condition:
        passed += 1
        print(f'  OK  {label}')
    else:
        failed += 1
        errors.append(f'FAIL {label}: {detail}')
        print(f'FAIL  {label}: {detail}')


def test_detection_import():
    """check_fxl is importable and callable."""
    result = callable(check_fxl)
    check('check_fxl is callable', result)

    # Returns a 3-tuple
    import io
    import tempfile
    import zipfile
    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, 'w')
    opf = ('<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" '
           'version="2.0" unique-identifier="u"><metadata><dc:title>T</dc:title>'
           '</metadata></package>')
    z.writestr('content.opf', opf)
    z.close()
    with tempfile.NamedTemporaryFile(suffix='.epub', delete=False) as f:
        f.write(buf.getvalue())
        path = f.name
    try:
        result = check_fxl(path)
        check('check_fxl returns 3-tuple',
              isinstance(result, tuple) and len(result) == 3)
    finally:
        os.unlink(path)


def test_localization_api():
    """_() function works with EN/DE."""
    from fxldetect.localization import _
    # German UI language in test env
    en = _('FXL Scan')
    check('_(FXL Scan) returns string', isinstance(en, str) and len(en) > 0)
    # Should be 'FXL-Scan' in German or 'FXL Scan' in English
    check('_(FXL Scan) translates or falls back to English',
          en in ('FXL Scan', 'FXL-Scan'))


def test_get_config_api():
    """get_config() returns usable config."""
    from fxldetect.config import get_config
    cfg = get_config()
    check('config has column_label', 'column_label' in cfg)
    check('config has column_name', 'column_name' in cfg)
    # JSONConfig returns what was stored or default
    check('default label is string', isinstance(cfg.get('column_label'), str))


def test_config_widget_creation():
    """ConfigWidget can be created without crashing."""
    from PyQt5.Qt import QApplication, QWidget
    app = QApplication.instance() or QApplication([])
    from fxldetect.config import ConfigWidget
    w = ConfigWidget()
    check('ConfigWidget created', isinstance(w, QWidget))
    w.deleteLater()


def test_progressdialog_api():
    """ProgressDialog API methods exist with correct names."""
    from PyQt5.Qt import QApplication
    app = QApplication.instance() or QApplication([])
    from calibre.gui2.dialogs.progress import ProgressDialog

    pd = ProgressDialog('Test', 'Testing...', max=10)
    pd.show()

    # Test all the API calls the plugin uses
    api_checks = [
        ('canceled', hasattr(pd, 'canceled')),
        ('set_value', hasattr(pd, 'set_value')),
        ('set_msg', hasattr(pd, 'set_msg')),
        ('close', hasattr(pd, 'close')),
        ('_canceled()', callable(getattr(pd, '_canceled', None))),
    ]
    for name, ok in api_checks:
        check(f'ProgressDialog.{name} exists', ok)

    # Test that canceled is a bool, not a method
    canceled_val = pd.canceled
    check('ProgressDialog.canceled is bool', isinstance(canceled_val, bool))

    # Test set_value
    pd.set_value(5)
    check('ProgressDialog.set_value works', True)

    # Test set_msg
    pd.set_msg('Hello')
    check('ProgressDialog.set_msg works', True)

    pd.close()
    check('ProgressDialog.close works', True)


def test_column_lifecycle():
    """Create a temp Calibre library, add books, create column, write, read."""
    from calibre.library import db
    lib_dir = tempfile.mkdtemp(suffix='_smoke')
    d = db(lib_dir)

    # Create column
    d.new_api.create_custom_column('fxl_test', 'FXL Test', 'bool', False)
    col = d.backend.conn.execute(
        'SELECT id FROM custom_columns WHERE label=?', ('fxl_test',)
    ).fetchone()
    check('column created in DB', col is not None)

    if col is None:
        d.close()
        shutil.rmtree(lib_dir)
        return

    col_id = col[0]

    # Add a book
    mi = Metadata('Test Book', ['Author'])
    bid = d.create_book_entry(mi)

    # Write value via raw SQL (as the plugin does)
    d.backend.conn.execute(
        f'INSERT INTO custom_column_{col_id} (book, value) VALUES (?, ?)',
        (bid, 1)
    )

    # Read back via raw SQL
    row = d.backend.conn.execute(
        f'SELECT value FROM custom_column_{col_id} WHERE book=?', (bid,)
    ).fetchone()
    check('column write+read via raw SQL', row is not None and row[0] == 1)

    # Also test finding column via raw SQL (as _get_column_id does)
    row2 = d.backend.conn.execute(
        'SELECT id FROM custom_columns WHERE label=?', ('fxl_test',)
    ).fetchone()
    check('find column by label via raw SQL', row2 is not None and row2[0] == col_id)

    d.close()
    shutil.rmtree(lib_dir)


def test_info_dialog_api():
    """info_dialog can be called (no crash)."""
    from calibre.gui2 import info_dialog
    from PyQt5.Qt import QApplication
    app = QApplication.instance() or QApplication([])

    # info_dialog needs a parent widget
    from PyQt5.Qt import QWidget
    parent = QWidget()
    info_dialog(parent, 'Test', 'Test message', show=True)
    parent.deleteLater()
    check('info_dialog callable', True)


def test_qmessagebox_api():
    """QMessageBox construction (as the plugin uses it)."""
    from PyQt5.Qt import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])
    from PyQt5.Qt import QWidget
    parent = QWidget()

    msg = QMessageBox(parent)
    msg.setWindowTitle('Test')
    msg.setText('<b>Test</b>')
    msg.setInformativeText('Detail')
    msg.setIcon(QMessageBox.Information)
    msg.setStandardButtons(QMessageBox.Ok)
    parent.deleteLater()
    check('QMessageBox construction', True)


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import calibre.constants as cconst
    print('FXLDetect Smoke Tests')
    print(f'Calibre: {cconst.__version__}')
    print(f'Python:  {sys.version}')
    print()

    tests = [
        ('detection import', test_detection_import),
        ('localization API', test_localization_api),
        ('get_config API', test_get_config_api),
        ('ConfigWidget creation', test_config_widget_creation),
        ('ProgressDialog API', test_progressdialog_api),
        ('column lifecycle', test_column_lifecycle),
        ('info_dialog API', test_info_dialog_api),
        ('QMessageBox API', test_qmessagebox_api),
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
    if errors:
        print()
        for e in errors:
            print(e)
    sys.exit(1 if failed else 0)
