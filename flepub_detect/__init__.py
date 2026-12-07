#!/usr/bin/env python3
"""
FlePubDetect — Fixed-Layout EPUB Detection Plugin for Calibre

Erkennt Fixed-Layout EPUBs (Comics, Manga, Bilderbücher) anhand von
OPF-Metadaten und Content-Analyse und pflegt eine Custom Column '#fixed_layout'.

Installation:
  1. ZIP erstellen: cd flepub_detect && zip -r ../FlePubDetect.zip * -x '*.pyc' -x '__pycache__'
  2. Calibre → Einstellungen → Plugins → Plugin aus Datei laden
  3. Calibre neu starten
  4. Rechtsklick auf Toolbar → Symbolleiste anpassen → "Fixed-Layout Scan" hinzufügen

Lizenz: MIT
"""

from calibre.customize import InterfaceActionBase


class FlePubDetectPlugin(InterfaceActionBase):
    name                = 'FlePubDetect'
    description         = (
        'Erkennt Fixed-Layout EPUBs (Comics, Manga, Bilderbücher) '
        'anhand von OPF-Metadaten und Content-Analyse. '
        'Pflegt Custom Column #fixed_layout (Ja/Nein).'
    )
    supported_platforms = ['windows', 'osx', 'linux']
    author              = 'Daniel Küster'
    version             = (1, 0, 0)
    minimum_calibre_version = (5, 0, 0)
    actual_plugin       = 'calibre_plugins.flepub_detect.action:FlePubDetectAction'

    def is_customizable(self):
        return True

    def config_widget(self):
        from calibre_plugins.flepub_detect.config import ConfigWidget
        return ConfigWidget()

    def save_settings(self, config_widget):
        config_widget.accept()
