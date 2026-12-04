# FlePubDetect — Fixed-Layout EPUB Detection for Calibre

Erkennt Fixed-Layout EPUBs (Comics, Manga, Bilderbücher, Graphic Novels)
in deiner Calibre-Bibliothek und pflegt eine Custom Column `#fixed_layout`.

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