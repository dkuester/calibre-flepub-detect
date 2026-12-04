"""
Integration tests for FlePubDetect.

Tests the full plugin workflow using a real Calibre library:
1. Create a temp library
2. Add synthetic EPUBs (fixed-layout + normal)
3. Run detection
4. Create and populate custom column
5. Verify results

Usage:
    calibre-debug tests/test_integration.py
"""

import io
import os
import shutil
import sys
import tempfile
import textwrap
import zipfile

# Make detection.py importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from calibre.ebooks.metadata.book.base import Metadata
from calibre.library import db

from detection import check_flepub

# ── Synthetische EPUBs bauen (gleiche Helfer wie conftest.py) ────────────────

def _make_epub(opf_metadata: str, pages: list[dict]):
    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, 'w')
    manifest_items = []
    spine_items = []
    for i, p in enumerate(pages):
        item_id = f'item{i}'
        manifest_items.append(
            f'<item id="{item_id}" href="{p["name"]}" '
            f'media-type="application/xhtml+xml"/>'
        )
        props = p.get('properties', '')
        attr = f' properties="{props}"' if props else ''
        spine_items.append(f'<itemref idref="{item_id}" linear="yes"{attr}/>')
    opf = textwrap.dedent(f'''\
    <?xml version="1.0" encoding="utf-8"?>
    <package version="3.0" xmlns="http://www.idpf.org/2007/opf"
             unique-identifier="uid">
      <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:title>Test Book</dc:title>
        <dc:language>en</dc:language>
        {opf_metadata}
      </metadata>
      <manifest>
        {chr(10).join(manifest_items)}
      </manifest>
      <spine>
        {chr(10).join(spine_items)}
      </spine>
    </package>
    ''')
    z.writestr('OPS/content.opf', opf)
    for p in pages:
        z.writestr(f'OPS/{p["name"]}', p['content'])
    z.close()
    return buf.getvalue()


def _xhtml(body: str, viewport: str | None = None) -> str:
    vp = f'<meta name="viewport" content="{viewport}"/>' if viewport else ''
    return textwrap.dedent(f'''\
    <?xml version="1.0" encoding="utf-8"?>
    <html xmlns="http://www.w3.org/1999/xhtml">
      <head><title>P</title>{vp}</head>
      <body>{body}</body>
    </html>
    ''')


def _image_page():
    return _xhtml(
        '<img src="../Images/p.jpg" class="bg" alt=""/>',
        viewport='width=1200, height=1600'
    )


# ── Tests ────────────────────────────────────────────────────────────────────

passed = 0
failed = 0
errors = []


def _check(label, condition, detail=''):
    global passed, failed
    if condition:
        passed += 1
        print(f'  OK  {label}')
    else:
        failed += 1
        errors.append(f'FAIL {label}: {detail}')
        print(f'FAIL  {label}: {detail}')


def test_detection_on_file():
    """check_flepub on synthetic EPUB files (via temp dir)."""
    lib_dir = tempfile.mkdtemp(suffix='_flepub_test')

    # Fixed-layout EPUB (Kobo-style)
    fixed_data = _make_epub(
        '<meta name="fixed-layout" content="true"/>',
        [{'name': f'p{i:03d}.xhtml', 'content': _image_page(), 'in_spine': True}
         for i in range(15)]
    )
    fixed_path = os.path.join(lib_dir, 'fixed.epub')
    with open(fixed_path, 'wb') as f:
        f.write(fixed_data)

    # Normal EPUB (reflowable)
    normal_data = _make_epub('', [
        {'name': f'ch{i:03d}.xhtml',
         'content': _xhtml(f'<p>Chapter {i} text. </p>' * 10),
         'in_spine': True}
        for i in range(20)
    ])
    normal_path = os.path.join(lib_dir, 'normal.epub')
    with open(normal_path, 'wb') as f:
        f.write(normal_data)

    # Test
    is_fixed, sigs, _ = check_flepub(fixed_path)
    _check('fixed-layout EPUB detected', is_fixed, f'signals={sigs}')

    is_normal, _, _ = check_flepub(normal_path)
    _check('normal EPUB not detected', not is_normal)

    shutil.rmtree(lib_dir)


def test_column_create_and_write():
    """Custom column anlegen, befüllen, auslesen."""
    lib_dir = tempfile.mkdtemp(suffix='_flepub_test')
    d = db(lib_dir)

    # Column anlegen
    col_label = 'test_fixed'
    col_name = 'Test Fixed'
    d.new_api.create_custom_column(col_label, col_name, 'bool', False)

    # Column in FieldMetadata registrieren
    col = d.backend.conn.execute(
        'SELECT id, label, name, datatype FROM custom_columns WHERE label=?',
        (col_label,)
    ).fetchone()
    fm = d.new_api.field_metadata
    fm.add_custom_field(
        col[1], f'custom_column_{col[0]}', 'value', col[3],
        0, col[2], {}, True, False, False
    )

    key = f'#{col_label}'
    _check('column in field_metadata', key in fm)

    # Bücher anlegen
    mi1 = Metadata('Fixed Book', ['Test Author'])
    bid1 = d.new_api.create_book_entry(mi1)
    mi2 = Metadata('Normal Book', ['Test Author'])
    bid2 = d.new_api.create_book_entry(mi2)

    # Werte schreiben (via raw SQL wie im Plugin)
    tbl = f'custom_column_{col[0]}'  # noqa: E501
    d.backend.conn.execute(f'INSERT INTO {tbl} (book, value) VALUES (?, ?)', (bid1, 1))
    d.backend.conn.execute(f'INSERT INTO {tbl} (book, value) VALUES (?, ?)', (bid2, 0))

    # Auslesen via raw SQL (field_for hat Cache-Probleme bei neu angelegten Spalten)
    rows = d.backend.conn.execute(
        f'SELECT book, value FROM custom_column_{col[0]} ORDER BY book'
    ).fetchall()
    val_map = {r[0]: r[1] for r in rows}

    _check('fixed book = 1', val_map.get(bid1) == 1, f'got {val_map.get(bid1)}')
    _check('normal book = 0', val_map.get(bid2) == 0, f'got {val_map.get(bid2)}')

    d.close()
    shutil.rmtree(lib_dir)


def test_end_to_end_scan():
    """Kompletter Scan-Durchlauf: EPUBs in Bibliothek, detection, column schreiben."""
    lib_dir = tempfile.mkdtemp(suffix='_flepub_test')
    d = db(lib_dir)

    # EPUB-Dateien erstellen
    epub_dir = os.path.join(lib_dir, 'epubs')
    os.makedirs(epub_dir)

    fixed_data = _make_epub(
        '<meta name="fixed-layout" content="true"/>',
        [{'name': f'p{i:03d}.xhtml', 'content': _image_page(), 'in_spine': True}
         for i in range(12)]
    )
    with open(os.path.join(epub_dir, 'fixed.epub'), 'wb') as f:
        f.write(fixed_data)

    normal_data = _make_epub('', [
        {'name': f'ch{i:03d}.xhtml',
         'content': _xhtml(f'<p>Chapter {i} text.</p>' * 8),
         'in_spine': True}
        for i in range(15)
    ])
    with open(os.path.join(epub_dir, 'normal.epub'), 'wb') as f:
        f.write(normal_data)

    # Bücher in Calibre importieren
    book_ids = d.add_books(
        [os.path.join(epub_dir, 'fixed.epub'), os.path.join(epub_dir, 'normal.epub')],
        ['EPUB', 'EPUB'],
        [Metadata('Fixed Book', ['Author']), Metadata('Normal Book', ['Author'])],
        return_ids=True
    )[1] or []
    _check(f'books imported ({len(book_ids)} IDs)', len(book_ids) == 2,
           f'got {len(book_ids)}')
    if len(book_ids) < 2:
        shutil.rmtree(lib_dir)
        return

    # Bücher identifizieren (welches ist welches?)
    bid_fixed = None
    bid_normal = None
    for bid in book_ids:
        d.new_api.get_metadata(bid)
        path = d.new_api.field_for('path', bid)
        dirp = os.path.join(lib_dir, path)
        epubs = [f for f in os.listdir(dirp) if f.endswith('.epub')]
        if epubs:
            is_fixed, _, _ = check_flepub(os.path.join(dirp, epubs[0]))
            if is_fixed:
                bid_fixed = bid
            else:
                bid_normal = bid

    _check('fixed book found', bid_fixed is not None)
    _check('normal book found', bid_normal is not None)

    # Column anlegen + befüllen
    d.new_api.create_custom_column('fixed_layout', 'Fixed Layout', 'bool', False)
    col = d.backend.conn.execute(
        'SELECT id, label FROM custom_columns WHERE label=?', ('fixed_layout',)
    ).fetchone()

    fm = d.new_api.field_metadata
    col_table = f'custom_column_{col[0]}'
    fm.add_custom_field(  # noqa: E501
        col[1], col_table, 'value', 'bool', 0, 'Fixed Layout', {}, True, False, False
    )

    # Ergebnisse schreiben (wie das Plugin)
    results = {}
    if bid_fixed:
        results[bid_fixed] = 1
    if bid_normal:
        results[bid_normal] = 0

    d.backend.conn.execute(f'DELETE FROM {col_table}')
    for bid, val in results.items():
        d.backend.conn.execute(f'INSERT INTO {col_table} (book, value) VALUES (?, ?)', (bid, val))

    # Verifizieren via raw SQL
    rows = d.backend.conn.execute(f'SELECT book, value FROM {col_table}').fetchall()
    val_map = {r[0]: r[1] for r in rows}
    if bid_fixed:
        _check('fixed book column = 1', val_map.get(bid_fixed) == 1, f'got {val_map.get(bid_fixed)}')
    if bid_normal:
        _check('normal book column = 0', val_map.get(bid_normal) == 0, f'got {val_map.get(bid_normal)}')

    d.close()
    shutil.rmtree(lib_dir)


def test_add_book_from_bytes():
    """Buch aus Bytes-Array hinzufügen (simuliert Import)."""
    lib_dir = tempfile.mkdtemp(suffix='_flepub_test')
    d = db(lib_dir)

    fixed_data = _make_epub(
        '<meta property="rendition:layout">pre-paginated</meta>',
        [{'name': f'p{i:03d}.xhtml', 'content': _image_page(), 'in_spine': True}
         for i in range(8)]
    )

    # Buch via create_book_entry + add_format (Dateipfad) hinzufügen
    from calibre.ebooks.metadata.book.base import Metadata
    mi = Metadata('EPUB3 Fixed', ['Author'])
    bid = d.create_book_entry(mi)

    # EPUB als Datei schreiben, dann add_format mit Pfad aufrufen
    epub_path = os.path.join(lib_dir, '..', 'book.epub')
    with open(epub_path, 'wb') as f:
        f.write(fixed_data)
    d.new_api.add_format(bid, 'EPUB', epub_path)

    # Format prüfen
    fmt = d.new_api.has_format(bid, 'EPUB')
    _check('EPUB format stored', fmt is True)

    # Pfad finden und check_flepub ausführen
    path = d.new_api.field_for('path', bid)
    dirp = os.path.join(lib_dir, path)
    epubs = [f for f in os.listdir(dirp) if f.endswith('.epub')]
    _check('EPUB file exists', len(epubs) > 0)

    if epubs:
        is_fixed, sigs, _ = check_flepub(os.path.join(dirp, epubs[0]))
        _check('detected as fixed-layout', is_fixed, f'signals={sigs}')

    d.close()
    shutil.rmtree(lib_dir)


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import calibre.constants as cconst
    print('FlePubDetect Integration Tests')
    print(f'Calibre: {cconst.__version__}')
    print(f'Python:  {sys.version}')
    print()

    test_detection_on_file()
    test_column_create_and_write()
    test_end_to_end_scan()
    test_add_book_from_bytes()

    print()
    print(f'=== {passed} passed, {failed} failed ===')
    if errors:
        print()
        for e in errors:
            print(e)
    sys.exit(1 if failed else 0)
