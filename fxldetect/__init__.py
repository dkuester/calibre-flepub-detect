#!/usr/bin/env python3
"""
FXLDetect — Fixed-Layout EPUB Detection Plugin for Calibre

Erkennt Fixed-Layout EPUBs (Comics, Manga, Bilderbücher) anhand von
OPF-Metadaten und Content-Analyse und pflegt eine Custom Column '#fixed_layout'.

Installation:
  1. ZIP erstellen: cd fxldetect && zip -r ../FXLDetect.zip * -x '*.pyc' -x '__pycache__'
  2. Calibre → Einstellungen → Plugins → Plugin aus Datei laden
  3. Calibre neu starten
  4. Rechtsklick auf Toolbar → Symbolleiste anpassen → "Fixed-Layout Scan" hinzufügen

Lizenz: MIT
"""

from calibre.customize import InterfaceActionBase

try:
    from calibre_plugins.fxldetect.localization import _
except ImportError:
    from localization import _


def _load_icon():
    """Load images/page.png from the plugin ZIP or development directory."""
    import os
    import zipfile

    from PyQt5.Qt import QIcon, QPixmap

    # When loaded from a ZIP, __file__ points inside the ZIP
    # Try __file__ as the ZIP path first, then fall back to dev path
    plugin_dir = os.path.dirname(os.path.abspath(__file__))

    if plugin_dir.endswith('.zip'):
        # Loaded from ZIP — try __file__ or plugin_dir
        for path in (os.path.abspath(__file__), plugin_dir):
            if os.path.isfile(path) or zipfile.is_zipfile(path):
                with zipfile.ZipFile(path) as z:
                    try:
                        data = z.read('images/page.png')
                        pixmap = QPixmap()
                        pixmap.loadFromData(data)
                        return QIcon(pixmap)
                    except KeyError:
                        pass

    # Dev path: images/ next to __init__.py
    path = os.path.join(os.path.dirname(__file__), 'images', 'page.png')
    if os.path.exists(path):
        pixmap = QPixmap(path)
        if not pixmap.isNull():
            return QIcon(pixmap)

    return QIcon()


class FXLDetectPlugin(InterfaceActionBase):
    name                = 'FXLDetect'
    description         = (
        'Detects Fixed-Layout EPUBs (Comics, Manga, Picture Books) '
        'via OPF metadata and content analysis. '
        'Maintains a custom column #fxl (Yes/No).'
    )
    supported_platforms = ['windows', 'osx', 'linux']
    author              = 'Daniel Küster'
    version             = (1, 0, 0)
    minimum_calibre_version = (5, 0, 0)
    actual_plugin       = 'calibre_plugins.fxldetect.action:FXLDetectAction'

    def is_customizable(self):
        return True

    def config_widget(self):
        from calibre_plugins.fxldetect.config import ConfigWidget
        return ConfigWidget(self)

    def save_settings(self, config_widget):
        if not config_widget.accept():
            raise ValueError(_('Invalid settings'))
