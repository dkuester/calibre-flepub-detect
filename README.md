# FlePubDetect — FXL EPUB Detection for Calibre

Calibre has no built-in way to identify or filter Fixed-Layout (FXL)
EPUBs — pre-paginated comics, manga, picture books, graphic novels.
If your library contains many such titles, there is no way to tell them
apart from reflowable EPUBs — until now.

FlePubDetect scans your library, detects FXL EPUBs using multiple
methods (OPF metadata, content analysis), and maintains a Yes/No custom
column (default: `#fxl`) that you can filter, sort, and search on.

The column name is **configurable** via
Einstellungen → Pluglinge → FlePubDetect → Anpassen.

## Installation

1. **Plugin herunterladen**: ZIP aus dem [Releases](https://github.com/dkuester/calibre-flepub-detect/releases)-Bereich
2. **Calibre öffnen** → Einstellungen → Plugins → **Plugin aus Datei laden**
3. ZIP auswählen → Calibre neustarten
4. **Button zur Toolbar hinzufügen**: Rechtsklick auf die Toolbar →
   „Symbolleiste anpassen" → „Fixed-Layout Scan" nach rechts verschieben

## Funktionen

- **Toolbar-Button**: Scannt die gesamte Bibliothek mit Fortschrittsanzeige
- **Auto-Scan nach Import**: Neue Bücher werden automatisch erkannt
- **Custom Column**: `#fixed_layout` (Ja/Nein) — filterbar in Calibre
- **Keine externen Abhängigkeiten**: Nur Calibre + Python-Standardbibliothek
- **Kein Internet, kein API-Key**: Läuft komplett lokal

## Erkennungsmethoden

| Stufe | Methode | Beispiele |
|-------|---------|-----------|
| 1 (definitiv) | `rendition:layout=pre-paginated` | EPUB 3 Standard |
| 1 (definitiv) | `fixed-layout=true` (Kobo) | Kobo-Comics, Manga |
| 1 (definitiv) | `book-type=comic` (Kobo) | Kobo-Comics |
| 2 (stark) | Viewport mit festen Dimensionen + Bildseiten | KFX-Konvertierungen |
| 2 (stark) | `page-spread-left/right` + Bilddominanz | EPUB 3 Fixed-Layout |

## In Calibre filtern

- `#fixed_layout:true` → Alle Fixed-Layout EPUBs
- `#fixed_layout:false` → Normale EPUBs

## Selbst bauen

```bash
git clone https://github.com/dkuester/calibre-flepub-detect.git
cd calibre-flepub-detect/flepub_detect
zip -r ../FlePubDetect.zip . -x '*.pyc' -x '__pycache__/*'
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

## Lizenz

MIT