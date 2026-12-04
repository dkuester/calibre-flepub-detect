"""
Pytest fixtures: helpers to create synthetic EPUBs for testing.
"""

import io
import textwrap
import zipfile

import pytest


def _make_epub(opf_metadata: str, pages: list[dict], files: dict | None = None):
    """
    Build a synthetic EPUB (ZIP) in memory and return its bytes.

    opf_metadata: XML snippet inserted inside <metadata>...</metadata>.
    pages: list of dicts with keys:
        - 'name': filename (e.g. 'page_001.xhtml')
        - 'content': full XHTML string
        - 'in_spine': True/False
        - 'properties': optional string like 'page-spread-left'
    files: optional dict of extra files {path: content}.
    """
    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, 'w')

    # Build OPF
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
        spine_items.append(
            f'<itemref idref="{item_id}" linear="yes"{attr}/>'
        )

    # Add extra files to manifest
    if files:
        for fname in files:
            eid = f'ext_{fname.replace("/", "_").replace(".", "_")}'
            manifest_items.append(
                f'<item id="{eid}" href="{fname}" '
                f'media-type="application/octet-stream"/>'
            )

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
    if files:
        for fname, content in files.items():
            z.writestr(fname, content)

    z.close()
    return buf.getvalue()


def _xhtml_page(body: str, viewport: str | None = None) -> str:
    """Build a minimal XHTML page."""
    vp_tag = ''
    if viewport:
        vp_tag = f'<meta name="viewport" content="{viewport}"/>'
    return textwrap.dedent(f'''\
    <?xml version="1.0" encoding="utf-8"?>
    <html xmlns="http://www.w3.org/1999/xhtml">
      <head><title>Page</title>{vp_tag}</head>
      <body>{body}</body>
    </html>
    ''')


def _image_page(width: int = 1200, height: int = 1600) -> str:
    """Simulate a fixed-layout page: one image, no <p>, minimal text."""
    return _xhtml_page(
        '<img src="../Images/page.jpg" class="backgroundimage" alt="page"/>',
        viewport=f'width={width}, height={height}'
    )


# ── Public fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def fixed_layout_epub():
    """EPUB 3 with rendition:layout=pre-paginated + image pages."""
    pages = [_image_page() for _ in range(10)]
    return _make_epub(
        opf_metadata='<meta property="rendition:layout">pre-paginated</meta>',
        pages=[{'name': f'page_{i:03d}.xhtml', 'content': c, 'in_spine': True}
               for i, c in enumerate(pages)]
    )


@pytest.fixture
def kobo_fixed_epub():
    """Kobo-style fixed-layout with meta tags and page-spread."""
    pages = []
    for i in range(20):
        props = 'page-spread-left' if i % 2 == 0 else 'page-spread-right'
        pages.append({
            'name': f'page_{i:03d}.xhtml',
            'content': _image_page(),
            'in_spine': True,
            'properties': props
        })
    return _make_epub(
        opf_metadata=(
            '<meta name="fixed-layout" content="true"/>'
            '<meta name="book-type" content="comic"/>'
        ),
        pages=pages
    )


@pytest.fixture
def reflowable_epub():
    """Regular reflowable EPUB with text content, no fixed-layout indicators."""
    pages = []
    for i in range(20):
        pages.append({
            'name': f'chapter_{i:03d}.xhtml',
            'content': _xhtml_page(
                f'<p>This is paragraph {i} with substantial text content.</p>' * 10
            ),
            'in_spine': True
        })
    return _make_epub(
        opf_metadata='',
        pages=pages
    )


@pytest.fixture
def responsive_viewport_epub():
    """EPUB with responsive viewport (device-width) — NOT fixed-layout."""
    pages = []
    for i in range(15):
        pages.append({
            'name': f'page_{i:03d}.xhtml',
            'content': _xhtml_page(
                '<p>Some text content with an image:</p>'
                '<img src="photo.jpg" alt="photo"/>',
                viewport='width=device-width, initial-scale=1'
            ),
            'in_spine': True
        })
    return _make_epub(
        opf_metadata='',
        pages=pages
    )


@pytest.fixture
def ibooks_fixed_epub():
    """Apple iBooks fixed-layout EPUB."""
    pages = [_image_page() for _ in range(12)]
    return _make_epub(
        opf_metadata='<meta property="ibooks:binding">false</meta>',
        pages=[{'name': f'page_{i:03d}.xhtml', 'content': c, 'in_spine': True}
               for i, c in enumerate(pages)]
    )


@pytest.fixture
def no_opf_epub():
    """Malformed EPUB without OPF."""
    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, 'w')
    z.writestr('random.txt', 'not an opf')
    z.close()
    return buf.getvalue()


@pytest.fixture
def bad_zip():
    """Not a valid ZIP at all."""
    return b'this is not a zip file'


@pytest.fixture
def short_novella_epub():
    """Short book with few XHTML files (should NOT be detected as fixed-layout)."""
    pages = []
    for i in range(4):
        pages.append({
            'name': f'chapter_{i:03d}.xhtml',
            'content': _xhtml_page(
                f'<p>Short chapter {i} text content.</p>' * 5
            ),
            'in_spine': True
        })
    return _make_epub(
        opf_metadata='',
        pages=pages
    )


@pytest.fixture
def mixed_epub():
    """EPUB with some image pages but also substantial text — ambiguous."""
    pages = []
    # First 3 pages are image-like
    for i in range(3):
        pages.append({
            'name': f'img_{i:03d}.xhtml',
            'content': _image_page(),
            'in_spine': True
        })
    # Next 10 pages are text
    for i in range(10):
        pages.append({
            'name': f'chapter_{i:03d}.xhtml',
            'content': _xhtml_page(
                f'<p>Chapter {i} with real text content.</p>' * 20
            ),
            'in_spine': True
        })
    return _make_epub(
        opf_metadata='',
        pages=pages
    )


