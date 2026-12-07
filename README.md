# FXLDetect — FXL EPUB Detection for Calibre

Calibre has no built-in way to identify or filter Fixed-Layout (FXL)
EPUBs — pre-paginated comics, manga, picture books, graphic novels.
If your library contains many such titles, there is no way to tell them
apart from reflowable EPUBs — until now.

FXLDetect scans your library, detects FXL EPUBs using multiple methods
(OPF metadata, content analysis), and maintains a Yes/No custom column
(default: `#fxl`) that you can filter, sort, and search on.

The column name is **configurable** via
Preferences → Plugins → FXLDetect → Customize plugin.

## Installation

1. **Download the plugin**: ZIP from the [Releases](https://github.com/dkuester/calibre-flepub-detect/releases) page
2. **Open Calibre** → Preferences → Plugins → **Load plugin from file**
3. Select the ZIP → restart Calibre
4. **Add button to toolbar**: Right-click the toolbar →
   "Customize the toolbar" → Add "FXLDetect" from the left list

## Features

- **Toolbar button**: Scans the entire library with progress bar
- **Auto-scan after import**: New books are detected automatically
- **Custom column**: `#fxl` (Yes/No) — filterable in Calibre
- **Configurable column name**: Set via Preferences → Plugins → FXLDetect
- **No external dependencies**: Calibre + Python stdlib only
- **Works offline**: No internet, no API key required
- **Bilingual**: English and German (auto-detects Calibre UI language)

## Detection methods

| Level | Method | Examples |
|-------|--------|----------|
| 1 (definitive) | `rendition:layout=pre-paginated` | EPUB 3 standard |
| 1 (definitive) | `fixed-layout=true` (Kobo) | Kobo comics, manga |
| 1 (definitive) | `book-type=comic` (Kobo) | Kobo comics |
| 2 (strong) | Fixed viewport + image-dominant pages | KFX conversions |
| 2 (strong) | `page-spread-left/right` + image dominance | EPUB 3 fixed-layout |

## Filtering in Calibre

- `#fxl:true` → All FXL EPUBs
- `#fxl:false` → Reflowable EPUBs

## Building from source

```bash
git clone https://github.com/dkuester/calibre-flepub-detect.git
cd calibre-flepub-detect/fxldetect
zip -r ../FXLDetect.zip . -x '*.pyc' -x '__pycache__/*'
```

## Running tests

```bash
# Unit tests (no Calibre needed)
pip install -r requirements-dev.txt
pytest tests/ -v

# Integration tests (Calibre required)
calibre-debug tests/check_integration.py
calibre-debug tests/check_smoke.py
calibre-debug tests/check_localization.py
```

## License

MIT