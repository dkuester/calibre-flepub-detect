"""
Simple bilingual (EN/DE) localization for FXLDetect.

Uses Calibre's UI language preference. No .po/.mo files needed.
"""

from calibre.utils.config import prefs

_ui_lang = None


def _get_lang():
    global _ui_lang
    if _ui_lang is None:
        try:
            _ui_lang = prefs['language']
        except Exception:
            _ui_lang = 'en'
    return _ui_lang


_STRINGS = {
    # Column setup dialog
    'Column Setup': {
        'de': 'Spalte einrichten',
    },
    'Choose the custom column that FXLDetect should use.\n'
    'The column will be created on first scan.': {
        'de': 'Wähle die Custom Column, die FXLDetect verwenden soll.\n'
              'Die Spalte wird beim ersten Scan angelegt.',
    },
    'Column label:': {
        'de': 'Spalten-Label:',
    },
    'Column name:': {
        'de': 'Spalten-Name:',
    },
    'The label is the internal name (e.g. #fxl).\n'
    'The name appears in the column header.\n'
    'Filter in Calibre: <label>:true  (e.g. #fxl:true)': {
        'de': 'Das Label ist der interne Name (z.B. #fxl).\n'
              'Der Name wird in der Spaltenüberschrift angezeigt.\n'
              'Filter in Calibre: <label>:true  (z.B. #fxl:true)',
    },
    'Column label cannot be empty.': {
        'de': 'Das Spalten-Label darf nicht leer sein.',
    },
    'Error': {
        'de': 'Fehler',
    },

    # Config dialog (Preferences)
    'FXLDetect -- Column Setup': {
        'de': 'FXLDetect -- Spalte einrichten',
    },

    # Toolbar / button
    'FXL Scan': {
        'de': 'FXL-Scan',
    },
    'Scan library for Fixed-Layout EPUBs (Comics, Manga, ...)\n'
    'Uses column #{label} (Yes/No).': {
        'de': 'Durchsuche Bibliothek nach Fixed-Layout-EPUBs '
              '(Comics, Manga, ...)\n'
              'Nutzt Spalte #{label} (Ja/Nein).',
    },
    'Scan library for FXL EPUBs': {
        'de': 'Durchsuche Bibliothek nach FXL-EPUBs',
    },

    # Progress dialog
    'Scanning EPUBs for Fixed-Layout...': {
        'de': 'Durchsuche EPUBs nach Fixed-Layout...',
    },

    # No EPUBs found
    'No EPUBs': {
        'de': 'Keine EPUBs',
    },
    'No EPUBs found in the library.': {
        'de': 'Keine EPUBs in der Bibliothek gefunden.',
    },

    # Scan cancelled
    'Scan cancelled': {
        'de': 'Scan abgebrochen',
    },
    'Scan was cancelled.\n'
    '{count} FXL EPUBs found so far.\n\n'
    'Click again to continue.': {
        'de': 'Scan wurde abgebrochen.\n'
              '{count} FXL-EPUBs bisher erkannt.\n\n'
              'Einfach nochmal klicken, um fortzufahren.',
    },

    # Scan complete
    '{fxl} FXL EPUBs found': {
        'de': '{fxl} FXL-EPUBs erkannt',
    },
    '{other} reflowable EPUBs': {
        'de': '{other} normale EPUBs',
    },
    'Filter: {filter}  (Yes/No column)': {
        'de': 'Filter: {filter}  (Ja/Nein-Spalte)',
    },

    # Scan failed
    'Scan failed': {
        'de': 'Fehler beim Scannen',
    },

    # Column creation error
    'Column could not be created:\n{msg}': {
        'de': 'Spalte konnte nicht angelegt werden:\n{msg}',
    },
    'Invalid settings': {
        'de': 'Ungültige Einstellungen',
    },
}


def _(text, **kwargs):
    """Translate text to the current UI language.

    Falls back to English if no translation is available.
    Supports {placeholder} substitution via kwargs.
    """
    lang = _get_lang()
    if lang == 'en':
        translated = text
    else:
        entry = _STRINGS.get(text, {})
        translated = entry.get(lang, text)
    if kwargs:
        translated = translated.format(**kwargs)
    return translated
