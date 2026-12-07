## v1.1.0 – 2026-12-07

### Added
- **Bilingual localization (EN/DE)**: Plugin detects Calibre's UI language automatically, all dialogs and messages available in English and German
- **Configurable column name**: User is prompted on first scan, can be changed anytime via Preferences → Plugins → FXLDetect → Customize
- **Toolbar icon**: `page.png` from Calibre's theme, bundled in the plugin ZIP
- **Button disabled during scan**: Prevents re-entrancy from `processEvents()`
- **Backward compatibility**: Old `#fixed_layout` column is detected and migrated automatically
- **Tests**: 53 total — 28 unit, 13 integration, 8 smoke, 4 localization
- **CI**: GitHub Actions (3.10 / 3.12 / 3.14), ruff linting, pytest coverage 92%

### Changed
- **Renamed**: `FlePubDetect` → `FXLDetect`, `check_flepub()` → `check_fxl()`
- **Default column**: `#fxl` (was `#fixed_layout`)
- **Config dialog**: `QWidget` instead of `QDialog` to avoid duplicate OK/Cancel buttons
- **Code quality**: Removed scan loop duplication, replaced silent `except: pass` with `traceback.print_exc()`
- **TDD standard**: Saved as skill for all future development

### Fixed
- `ProgressDialog` API: `was_cancelled()` / `wasCanceled()` / `_canceled()` → `canceled`
- `ProgressDialog.set_label()` → `set_msg()`
- `QDialog.exec_()` → `exec()` (PyQt6)
- `QDialog.Accepted` → `QDialog.DialogCode.Accepted` (PyQt6 enum)
- `QDialogButtonBox.Ok` → `QDialogButtonBox.StandardButton.Ok` (PyQt6 enum)
- `ConfigProxy.get('language', 'en')` → `prefs['language']` with try/except
- `get_icons()` removed (does not exist in Calibre 9.x), bundled `page.png` instead
- Column write: raw SQL fallback for stale `field_metadata` cache