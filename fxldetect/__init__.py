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
