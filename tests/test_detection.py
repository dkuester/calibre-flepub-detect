"""
Tests for the Fixed-Layout EPUB detection logic.

The `check_flepub()` function is pure Python (stdlib only) — no Calibre
dependency.  These tests run in any Python 3.10+ environment.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from detection import check_flepub


class TestDefinitiveSignals:
    """Level 1 signals — a single indicator is enough."""

    def test_rendition_layout_pre_paginated(self, fixed_layout_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(fixed_layout_epub)
        is_fixed, signals, detail = check_flepub(str(epub))
        assert is_fixed is True
        assert any('rendition:layout=pre-paginated' in s for s in signals)
        assert 'Level' in detail

    def test_kobo_fixed_layout(self, kobo_fixed_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(kobo_fixed_epub)
        is_fixed, signals, detail = check_flepub(str(epub))
        assert is_fixed is True
        assert any('fixed-layout=true' in s for s in signals)
        assert any('book-type=comic' in s for s in signals)

    def test_kobo_book_type_comic_alone(self, tmp_path):
        """book-type=comic alone (without fixed-layout=true) is enough."""
        from tests.conftest import _image_page, _make_epub
        pages = [_image_page() for _ in range(10)]
        epub_data = _make_epub(
            opf_metadata='<meta name="book-type" content="comic"/>',
            pages=[{'name': f'p{i:03d}.xhtml', 'content': c, 'in_spine': True}
                   for i, c in enumerate(pages)]
        )
        epub = tmp_path / 'test.epub'
        epub.write_bytes(epub_data)
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is True
        assert any('book-type=comic' in s for s in signals)

    def test_ibooks_binding_false(self, ibooks_fixed_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(ibooks_fixed_epub)
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is True
        assert any('ibooks:binding=false' in s for s in signals)


class TestContentAnalysis:
    """Level 2+3 signals based on content structure."""

    def test_image_dominant_epub(self, tmp_path):
        """All image pages, no viewport meta — detected via image-dominance."""
        from tests.conftest import _make_epub, _xhtml_page
        pages = []
        for i in range(30):
            body = f'<img src="p{i}.jpg" class="bg" alt=""/>'
            content = _xhtml_page(body)
            pages.append({'name': f'p{i:03d}.xhtml', 'content': content, 'in_spine': True})
        epub = tmp_path / 'test.epub'
        epub.write_bytes(_make_epub('', pages))
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is True
        assert any('image-dominant' in s for s in signals)

    def test_viewport_plus_image(self, tmp_path):
        """Fixed viewport + image pages = strong signal."""
        from tests.conftest import _image_page, _make_epub
        pages = [_image_page() for _ in range(15)]
        epub = tmp_path / 'test.epub'
        epub.write_bytes(
            _make_epub('', [{'name': f'p{i:03d}.xhtml', 'content': c, 'in_spine': True}
                            for i, c in enumerate(pages)])
        )
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is True
        assert any('viewport+image' in s for s in signals)


class TestNonFixedLayout:
    """These should NOT be detected as fixed-layout."""

    def test_reflowable_epub(self, reflowable_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(reflowable_epub)
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is False

    def test_responsive_viewport(self, responsive_viewport_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(responsive_viewport_epub)
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is False

    def test_short_novella(self, short_novella_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(short_novella_epub)
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is False

    def test_mixed_epub_not_fixed(self, mixed_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(mixed_epub)
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is False


class TestEdgeCases:
    """Malformed inputs should not crash."""

    def test_no_opf(self, no_opf_epub, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(no_opf_epub)
        is_fixed, signals, detail = check_flepub(str(epub))
        assert is_fixed is False
        assert 'no OPF' in detail

    def test_bad_zip(self, bad_zip, tmp_path):
        epub = tmp_path / 'test.epub'
        epub.write_bytes(bad_zip)
        is_fixed, signals, detail = check_flepub(str(epub))
        assert is_fixed is False
        assert 'unreadable' in detail

    def test_nonexistent_file(self):
        is_fixed, signals, detail = check_flepub('/nonexistent/path.epub')
        assert is_fixed is False
        assert 'unreadable' in detail

    def test_empty_epub(self, tmp_path):
        from tests.conftest import _make_epub
        epub = tmp_path / 'test.epub'
        epub.write_bytes(_make_epub('', []))
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is False


class TestPageSpreadDetection:
    """page-spread-left/right in spine items."""

    def test_page_spread_signal(self, tmp_path):
        from tests.conftest import _image_page, _make_epub
        pages = []
        for i in range(8):
            props = 'page-spread-left' if i % 2 == 0 else 'page-spread-right'
            pages.append({
                'name': f'p{i:03d}.xhtml',
                'content': _image_page(),
                'in_spine': True,
                'properties': props
            })
        epub = tmp_path / 'test.epub'
        epub.write_bytes(_make_epub('', pages))
        is_fixed, signals, _ = check_flepub(str(epub))
        assert is_fixed is True
        assert any('page-spread' in s for s in signals)


class TestRealWorldFixtures:
    """Tests using real EPUBs from the library (if available)."""

    REAL_EPUB_DIR = os.path.expanduser('~/Calibre-Bibliothek')
    KNOWN_FLEPUBS = [
        # (author_dir, book_dir) — relative paths inside the library
        ('Junji Ito', 'Sensor (1102)'),
        ('Yu Sasuga', 'Terra Formars 01 (299)'),
    ]
    KNOWN_REFLOWABLES = [
        ('Andrzej Sapkowski', 'Der letzte Wunsch (456)'),
        ('Lee Child', 'Killing Floor (460)'),
    ]

    def _find_epub(self, author, book_dir):
        path = os.path.join(self.REAL_EPUB_DIR, author, book_dir)
        if not os.path.isdir(path):
            return None
        epubs = [f for f in os.listdir(path) if f.endswith('.epub')]
        return os.path.join(path, epubs[0]) if epubs else None

    def test_known_flepubs(self):
        if not os.path.isdir(self.REAL_EPUB_DIR):
            pytest.skip('Library not found — skipping real-world tests')
        for author, book in self.KNOWN_FLEPUBS:
            epub = self._find_epub(author, book)
            if not epub:
                pytest.skip(f'Book not found: {author}/{book}')
            is_fixed, signals, _ = check_flepub(epub)
            assert is_fixed is True, f'{author}/{book} should be fixed-layout: {signals}'

    def test_known_reflowables(self):
        if not os.path.isdir(self.REAL_EPUB_DIR):
            pytest.skip('Library not found — skipping real-world tests')
        for author, book in self.KNOWN_REFLOWABLES:
            epub = self._find_epub(author, book)
            if not epub:
                pytest.skip(f'Book not found: {author}/{book}')
            is_fixed, signals, _ = check_flepub(epub)
            assert is_fixed is False, f'{author}/{book} should NOT be fixed-layout: {signals}'
