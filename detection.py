"""
Fixed-Layout EPUB detection logic.

Pure Python (stdlib only) — no Calibre dependency.
Can be tested in any Python 3.10+ environment.
"""

import os
import re
import zipfile


def check_flepub(epub_path):
    """Returns (is_fixed, signals, detail)."""
    try:
        z = zipfile.ZipFile(epub_path)
    except Exception:
        return False, [], 'unreadable'

    opf_files = [f for f in z.namelist() if f.endswith('.opf')]
    if not opf_files:
        z.close()
        return False, [], 'no OPF'

    opf = z.read(opf_files[0]).decode('utf-8', errors='replace')
    signals = []
    level = 0

    # Level 1: OPF metadata
    if re.search(r'rendition:layout["\s]*>pre-paginated<', opf, re.I) or \
       re.search(r'rendition:layout\s*=\s*["\']?pre-paginated["\'>\s]', opf, re.I):
        signals.append('rendition:layout=pre-paginated')
        level = max(level, 1)

    if re.search(r'<meta\s+name=["\']fixed-layout["\']\s+content=["\']true["\']', opf, re.I):
        signals.append('fixed-layout=true (Kobo)')
        level = max(level, 1)

    if re.search(r'<meta\s+name=["\']book-type["\']\s+content=["\']comic["\']', opf, re.I):
        signals.append('book-type=comic (Kobo)')
        level = max(level, 1)

    if re.search(r'ibooks:binding["\s]*>false<', opf, re.I):
        signals.append('ibooks:binding=false')
        level = max(level, 2)

    # Level 2: Content analysis
    xhtml_files = sorted(
        f for f in z.namelist()
        if (f.endswith('.xhtml') or f.endswith('.html'))
        and 'nav' not in f.lower()
        and 'toc' not in f.lower()
        and 'title' not in os.path.basename(f).lower()
    )

    if len(xhtml_files) >= 3:
        vp_fixed = 0
        img_only = 0
        has_p_count = 0
        total_size = 0
        page_spread = len(re.findall(r'page-spread-(left|right)', opf))

        for xf in xhtml_files:
            try:
                content = z.read(xf).decode('utf-8', errors='replace')
                total_size += len(content)

                vp = re.search(
                    r'<meta\s+name=["\']viewport["\']\s+content=["\']([^"\']+)',
                    content, re.I
                )
                if vp:
                    v = vp.group(1)
                    if re.match(r'width=\d+\s*,\s*height=\d+', v):
                        vp_fixed += 1

                txt = re.sub(r'<[^>]+>', '', content).strip()
                imgs = len(re.findall(r'<img[^>]+>', content))
                has_p = bool(re.search(r'<p[^>]*>', content, re.I))

                if has_p:
                    has_p_count += 1
                if imgs == 1 and len(txt) < 150 and len(content) < 3000 and not has_p:
                    img_only += 1
            except Exception:
                pass

        n = len(xhtml_files)
        vp_r = vp_fixed / n
        img_r = img_only / n
        has_p_r = has_p_count / n
        avg_sz = total_size / n

        if page_spread >= 2:
            signals.append(f'page-spread ({page_spread}x)')
            level = max(level, 2)

        if vp_r > 0.5 and img_r > 0.5:
            signals.append(f'viewport+image ({vp_fixed}/{n})')
            level = max(level, 2)
        elif img_r > 0.8 and n > 5:
            signals.append(f'image-dominant ({img_only}/{n})')
            level = max(level, 2)
        elif vp_r > 0.8 and has_p_r < 0.3:
            signals.append(f'viewport-fixed ({vp_fixed}/{n})')
            level = max(level, 3)

        if avg_sz < 2500 and n > 20 and has_p_r < 0.3:
            signals.append(f'small-pages ({avg_sz:.0f}b/page)')
            level = max(level, 3)

    z.close()

    if level >= 1:
        return True, signals, f'Level {level}'
    if level == 2 and signals:
        return True, signals, 'Level 2'
    if level >= 3 and len(signals) >= 2:
        return True, signals, f'Level 3 ({len(signals)} signals)'
    return False, signals, 'none'
