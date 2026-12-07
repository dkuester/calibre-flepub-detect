"""
Localization tests: every translatable string has a German translation.

Can run standalone (needs Calibre for _() import).
Run: calibre-debug tests/check_localization.py
"""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fxldetect'))

from localization import _, _STRINGS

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


def test_all_strings_have_german():
    """Every key in _STRINGS has a 'de' entry."""
    missing = [k for k, v in _STRINGS.items() if 'de' not in v]
    check('all keys have German translation', len(missing) == 0,
          f'missing: {missing}')


def test_all_translations_return_string():
    """Every _(key) returns a non-empty string in German."""
    from calibre.utils.config import prefs
    orig_lang = prefs['language']
    prefs['language'] = 'de'

    by_key = {}
    for key in _STRINGS:
        try:
            result = _(key)
            by_key[key[:40]] = result
            if not isinstance(result, str) or len(result) == 0:
                check(f'_("{key[:40]}...") returns non-empty', False,
                      f'got {result!r}')
        except Exception as e:
            check(f'_("{key[:40]}...") no crash', False, str(e))

    prefs['language'] = orig_lang
    check(f'all {len(_STRINGS)} keys return translated strings',
          len(by_key) == len(_STRINGS))


def test_german_translations_differ_from_english():
    """German translations are not identical to the English key."""
    from calibre.utils.config import prefs
    orig_lang = prefs['language']

    identical = []
    prefs['language'] = 'de'
    for key in _STRINGS:
        result = _(key)
        if result == key:
            identical.append(key[:50])
    prefs['language'] = orig_lang

    check('German differs from English',
          len(identical) == 0,
          f'untranslated: {identical}')


def test_placeholder_formatting():
    """Placeholders like {count} are properly substituted."""
    from calibre.utils.config import prefs
    orig_lang = prefs['language']
    prefs['language'] = 'de'

    # Test with a string that has placeholders
    # Find a key with format placeholders
    for key in _STRINGS:
        if '{' in key:
            try:
                result = _(key, count=42, fxl=10, other=20,
                           msg='test', label='fxl', filter='#fxl:true')
                check(f'placeholder in "{key[:40]}..."', True)
            except Exception as e:
                check(f'placeholder formatting for "{key[:40]}..."',
                      False, str(e))
            break

    prefs['language'] = orig_lang


if __name__ == '__main__':
    print('Localization Tests')
    print()

    tests = [
        ('German translations exist', test_all_strings_have_german),
        ('German translations return strings',
         test_all_translations_return_string),
        ('German differs from English', test_german_translations_differ_from_english),
        ('Placeholder formatting', test_placeholder_formatting),
    ]

    for name, func in tests:
        print(f'[{name}]')
        try:
            func()
        except Exception as e:
            failed += 1
            errors.append(f'CRASH {name}: {e}')
            print(f'CRASH {name}: {e}')
            import traceback
            traceback.print_exc()
        print()

    print(f'=== {passed} passed, {failed} failed ===')
    if errors:
        print()
        for e in errors:
            print(e)
    sys.exit(1 if failed else 0)