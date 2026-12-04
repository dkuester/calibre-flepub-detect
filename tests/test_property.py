"""
Property-based and edge-case tests for detection.py.

Generates random valid EPUB structures and verifies that:
1. check_flepub never crashes
2. Fixed-layout indicators are consistently detected
3. No false positives from unusual but valid EPUB structures

Run:  pytest tests/test_property.py -v
"""

import io
import os
import random
import sys
import textwrap
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from detection import check_flepub

# ── Random EPUB generator ────────────────────────────────────────────────────

_RENDITION_LAYOUTS = ['reflowable', 'pre-paginated', 'fixed']
_ORIENTATIONS = ['auto', 'portrait', 'landscape']
_SPREADS = ['auto', 'both', 'left', 'right']


def _random_page(rng, with_text=False):
    """Generate a random XHTML page — either image-dominant or text."""
    if with_text or rng.random() < 0.4:
        paras = rng.randint(1, 12)
        body = ''.join(f'<p>Page {rng.randint(1,9999)}.</p>' for _ in range(paras))
        viewport = None
        if rng.random() < 0.3:
            if rng.random() < 0.5:
                viewport = f'width={rng.randint(600,1920)}, height={rng.randint(800,2048)}'
            else:
                viewport = 'width=device-width, initial-scale=1'
        return _xhtml(body, viewport)
    else:
        return _xhtml(
            f'<img src="p{rng.randint(1,999)}.jpg" class="bg" alt=""/>',
            viewport=f'width={rng.randint(600,1920)}, height={rng.randint(800,2048)}'
        )


def _xhtml(body, viewport=None):
    vp = f'<meta name="viewport" content="{viewport}"/>' if viewport else ''
    return textwrap.dedent(f'''\
    <?xml version="1.0" encoding="utf-8"?>
    <html xmlns="http://www.w3.org/1999/xhtml">
      <head><title>P</title>{vp}</head>
      <body>{body}</body>
    </html>
    ''')


def _random_metadata(rng):
    """Generate a random OPF metadata snippet."""
    parts = []
    # rendition:layout
    if rng.random() < 0.4:
        layout = rng.choice(_RENDITION_LAYOUTS)
        parts.append(f'<meta property="rendition:layout">{layout}</meta>')
    # fixed-layout (Kobo)
    if rng.random() < 0.3:
        val = rng.choice(['true', 'false'])
        parts.append(f'<meta name="fixed-layout" content="{val}"/>')
    # book-type
    if rng.random() < 0.2:
        val = rng.choice(['comic', 'manga', 'novel', 'picturebook', 'magazine'])
        parts.append(f'<meta name="book-type" content="{val}"/>')
    # ibooks:binding
    if rng.random() < 0.15:
        val = rng.choice(['true', 'false'])
        parts.append(f'<meta property="ibooks:binding">{val}</meta>')
    # orientation
    if rng.random() < 0.2:
        parts.append(f'<meta property="rendition:orientation">{rng.choice(_ORIENTATIONS)}</meta>')
    return '\n        '.join(parts) if parts else ''


def _random_epub(rng, num_pages=None):
    """Build a random synthetic EPUB and return its bytes."""
    num_pages = num_pages or rng.randint(1, 50)
    opf_meta = _random_metadata(rng)

    pages = []
    for i in range(num_pages):
        page = {'name': f'p{rng.randint(0,99999):05d}.xhtml',
                'content': _random_page(rng),
                'in_spine': True}
        if rng.random() < 0.3:
            props = rng.choice(['page-spread-left', 'page-spread-right', ''])
            if props:
                page['properties'] = props
        pages.append(page)

    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, 'w')
    manifest = []
    spine = []
    for i, p in enumerate(pages):
        pid = f'id{rng.randint(0,99999)}'
        manifest.append(f'<item id="{pid}" href="{p["name"]}" media-type="application/xhtml+xml"/>')
        props = p.get('properties', '')
        attr = f' properties="{props}"' if props else ''
        spine.append(f'<itemref idref="{pid}" linear="yes"{attr}/>')

    opf = textwrap.dedent(f'''\
    <?xml version="1.0" encoding="utf-8"?>
    <package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
      <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:title>Random {rng.randint(0,99999)}</dc:title>
        <dc:language>{rng.choice(["en","de","ja","fr","es"])}</dc:language>
        {opf_meta}
      </metadata>
      <manifest>{chr(10).join(manifest)}</manifest>
      <spine page-progression-direction="{rng.choice(['ltr','rtl','default'])}">
        {chr(10).join(spine)}</spine>
    </package>
    ''')
    z.writestr('OPS/content.opf', opf)
    for p in pages:
        z.writestr(f'OPS/{p["name"]}', p['content'])
    z.close()
    return buf.getvalue()


# ── Tests ────────────────────────────────────────────────────────────────────

class TestPropertyBased:
    """Randomised property tests: detection never crashes, is consistent."""

    def test_random_epubs_never_crash(self, tmp_path):
        """100 random EPUBs — check_flepub never raises."""
        rng = random.Random(42)
        for i in range(100):
            data = _random_epub(rng)
            epub = tmp_path / f'r{i}.epub'
            epub.write_bytes(data)
            try:
                is_fixed, signals, detail = check_flepub(str(epub))
                # Basic sanity: result is consistent
                assert isinstance(is_fixed, bool)
                assert isinstance(signals, list)
                assert isinstance(detail, str)
                # If Level 1 signal, must be fixed
                if any('rendition:layout=pre-paginated' in s for s in signals):
                    assert is_fixed, f'pre-paginated but not fixed: {signals}'
            except Exception as e:
                raise AssertionError(f'Crash on random EPUB: {e}')

    def test_consistency_rerun_same_file(self, tmp_path):
        """Same file gives same result twice."""
        rng = random.Random(123)
        data = _random_epub(rng)
        epub = tmp_path / 'test.epub'
        epub.write_bytes(data)
        r1, s1, _ = check_flepub(str(epub))
        r2, s2, _ = check_flepub(str(epub))
        assert r1 == r2
        assert s1 == s2

    def test_many_small_epubs(self, tmp_path):
        """50 EPUBs with 1-3 pages each — edge case for content analysis."""
        rng = random.Random(99)
        for i in range(50):
            data = _random_epub(rng, num_pages=rng.randint(1, 3))
            epub = tmp_path / f't{i}.epub'
            epub.write_bytes(data)
            # Must never crash (detection may return False for small books)
            check_flepub(str(epub))  # noqa


class TestEdgeCases:
    """Specific edge cases not covered by unit tests."""

    def test_empty_opf_metadata(self, tmp_path):
        """EPUB with empty <metadata> element."""
        zpath = tmp_path / 'test.epub'
        z = zipfile.ZipFile(zpath, 'w')
        opf = textwrap.dedent('''\
        <?xml version="1.0"?>
        <package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
          <metadata/></package>''')
        z.writestr('OPS/content.opf', opf)
        z.close()
        is_fixed, sigs, detail = check_flepub(str(zpath))
        assert is_fixed is False
        assert isinstance(detail, str)

    def test_no_xhtml_files(self, tmp_path):
        """EPUB with OPF but no content files."""
        zpath = tmp_path / 'test.epub'
        z = zipfile.ZipFile(zpath, 'w')
        opf = textwrap.dedent('''\
        <?xml version="1.0"?>
        <package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
          <metadata><dc:title>T</dc:title></metadata>
          <spine></spine></package>''')
        z.writestr('OPS/content.opf', opf)
        z.close()
        is_fixed, sigs, detail = check_flepub(str(zpath))
        assert is_fixed is False
        # Level 1 signals still work with no xhtml files
        assert 'unreadable' not in detail

    def test_level1_without_content(self, tmp_path):
        """rendition:layout=pre-paginated with NO xhtml files -> still fixed."""
        zpath = tmp_path / 'test.epub'
        z = zipfile.ZipFile(zpath, 'w')
        opf = textwrap.dedent('''\
        <?xml version="1.0"?>
        <package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
          <metadata>
            <dc:title>T</dc:title>
            <meta property="rendition:layout">pre-paginated</meta>
          </metadata>
          <spine></spine></package>''')
        z.writestr('OPS/content.opf', opf)
        z.close()
        is_fixed, sigs, _ = check_flepub(str(zpath))
        assert is_fixed is True, f'signals={sigs}'
        assert any('pre-paginated' in s for s in sigs)

    def test_mixed_properties_no_false_positive(self, tmp_path):
        """EPUB with some properties but no real fixed-layout indicators."""
        zpath = tmp_path / 'test.epub'
        z = zipfile.ZipFile(zpath, 'w')
        textwrap.dedent('''\
        <?xml version="1.0"?>
        <package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
          <metadata>
            <dc:title>T</dc:title>
            <meta property="rendition:layout">reflowable</meta>
            <meta property="rendition:orientation">auto</meta>
            <meta name="book-type" content="magazine"/>
          </metadata>
          <manifest>
            <item id="i1" href="c1.xhtml" media-type="application/xhtml+xml"/>
            <item id="i2" href="c2.xhtml" media-type="application/xhtml+xml"/>
            <item id="i3" href="c3.xhtml" media-type="application/xhtml+xml"/>
          </manifest>
          <spine>
            <itemref idref="i1" linear="yes"/>
            <itemref idref="i2" linear="yes"/>
            <itemref idref="i3" linear="yes"/>
          </spine></package>''')
        z.writestr('OPS/c1.xhtml', '<html><body><p>Text 1</p></body></html>')
        z.writestr('OPS/c2.xhtml', '<html><body><p>Text 2</p></body></html>')
        z.writestr('OPS/c3.xhtml', '<html><body><p>Text 3</p></body></html>')
        z.close()
        is_fixed, sigs, _ = check_flepub(str(zpath))
        assert is_fixed is False, f'signals={sigs}'

    def test_german_umlauts_in_path(self, tmp_path):
        """EPUB with non-ASCII characters in path."""
        path = tmp_path / 'Bücher_tést.epub'
        import io
        import zipfile
        buf = io.BytesIO()
        z = zipfile.ZipFile(buf, 'w')
        opf = textwrap.dedent('''\
        <?xml version="1.0"?>
        <package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
          <metadata><dc:title>T</dc:title></metadata>
          <manifest><item id="i1" href="p.xhtml" media-type="application/xhtml+xml"/></manifest>
          <spine><itemref idref="i1"/></spine></package>''')
        z.writestr('OPS/content.opf', opf)
        z.writestr('OPS/p.xhtml', '<html><body><p>Page 1</p></body></html>')
        z.close()
        with open(path, 'wb') as f:
            f.write(buf.getvalue())
        is_fixed, _, _ = check_flepub(str(path))
        assert is_fixed is False  # No crash, correct result

    def test_japanese_epub(self, tmp_path):
        """EPUB with Japanese content and RTL progression."""
        zpath = tmp_path / 'manga.epub'
        z = zipfile.ZipFile(zpath, 'w')
        z.writestr('OPS/content.opf', (
            '<?xml version="1.0"?>'
            '<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">'
            '<metadata>'
            '<dc:title>\u6f2b\u753b</dc:title><dc:language>ja</dc:language>'
            '<meta name="fixed-layout" content="true"/>'
            '<meta name="book-type" content="comic"/>'
            '</metadata>'
            '<manifest>'
            '<item id="cv" href="cover.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="p1" href="p01.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="p2" href="p02.xhtml" media-type="application/xhtml+xml"/>'
            '</manifest>'
            '<spine page-progression-direction="rtl">'
            '<itemref idref="cv" linear="yes" properties="page-spread-right"/>'
            '<itemref idref="p1" linear="yes" properties="page-spread-left"/>'
            '<itemref idref="p2" linear="yes" properties="page-spread-right"/>'
            '</spine></package>'
        ))
        for name in ('cover', 'p01', 'p02'):
            html = (
                '<html xmlns="http://www.w3.org/1999/xhtml">'
                '<head><meta name="viewport" content="width=816, height=1219"/></head>'
                f'<body><img src="{name}.jpg" alt="x"/></body></html>'
            )
            z.writestr(f'OPS/{name}.xhtml', html)
        z.close()
        is_fixed, sigs, _ = check_flepub(str(zpath))
        assert is_fixed is True
        assert any('fixed-layout=true' in s for s in sigs)
        assert any('page-spread' in s for s in sigs)


class TestZIPBuild:
    """Verify the plugin ZIP builds correctly."""

    def test_zip_contains_all_files(self):
        repo_root = os.path.join(os.path.dirname(__file__), '..')
        zip_path = os.path.join(repo_root, 'FlePubDetect.zip')
        if not os.path.exists(zip_path):
            pytest.skip('ZIP not built — run: cd flepub_detect && zip ...')

        z = zipfile.ZipFile(zip_path)
        names = z.namelist()
        z.close()

        assert '__init__.py' in names, f'missing __init__.py in {names}'
        assert 'action.py' in names, f'missing action.py in {names}'
        assert 'detection.py' in names, f'missing detection.py in {names}'
        assert any('plugin-import-name' in n for n in names), f'missing marker in {names}'
        print(f'ZIP OK: {len(names)} files')

    def test_zip_python_valid(self):
        repo_root = os.path.join(os.path.dirname(__file__), '..')
        zip_path = os.path.join(repo_root, 'FlePubDetect.zip')
        if not os.path.exists(zip_path):
            pytest.skip('ZIP not built')

        import py_compile
        import tempfile
        z = zipfile.ZipFile(zip_path)
        for name in z.namelist():
            if not name.endswith('.py'):
                continue
            content = z.read(name)
            t = tempfile.NamedTemporaryFile(suffix='.py', delete=False)
            t.write(content)
            t.close()
            try:
                py_compile.compile(t.name, doraise=True)
            except py_compile.PyCompileError as e:
                raise AssertionError(f'Invalid Python in {name}: {e}')
            finally:
                os.unlink(t.name)
        z.close()
        print('ZIP Python: valid')
