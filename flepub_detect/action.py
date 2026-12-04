#!/usr/bin/env python3
"""
FlePubDetect — Calibre Action Plugin

Erkennt Fixed-Layout EPUBs (Comics, Manga, Bilderbücher) anhand von
OPF-Metadaten und Content-Analyse. Pflegt die Custom Column #fixed_layout.

Funktionen:
  - Toolbar-Button: scannt die gesamte Bibliothek (mit Fortschrittsanzeige)
  - Auto-Scan nach Bücher-Import (via data_added-Signal)
  - Erzeugt die Custom Column #fixed_layout (Ja/Nein) beim ersten Start

Installation:
  ZIP erstellen: cd flepub_detect && zip -r ../FlePubDetect.zip * -x '*.pyc' -x '__pycache__'
  In Calibre: Einstellungen → Plugins → Plugin aus Datei laden
  Calibre neu starten

Lizenz: MIT
"""

import os

from calibre.gui2 import info_dialog
from calibre.gui2.actions import InterfaceAction
from PyQt5.Qt import QIcon, QMessageBox, QPixmap

# Import detection logic — works both inside Calibre ZIP plugin and standalone
try:
    from calibre_plugins.flepub_detect.detection import check_flepub
except ImportError:
    from detection import check_flepub  # repo-root / development path

# ─── Column config ───────────────────────────────────────────────────────────
COLUMN_LABEL = 'fixed_layout'
COLUMN_NAME  = 'Fixed Layout'
COLUMN_TYPE  = 'bool'


# ═══════════════════════════════════════════════════════════════════════════════
#  Plugin action
# ═══════════════════════════════════════════════════════════════════════════════

class FlePubDetectAction(InterfaceAction):
    name = 'FlePub Detect'
    action_spec = ('Fixed-Layout Scan', None, 'Scan library for Fixed-Layout EPUBs', None)
    action_type = 'global'

    def genesis(self):
        """Called once when the plugin loads."""
        self._set_icon()
        self.qaction.setText('Fixed-Layout Scan')
        self.qaction.setToolTip(
            'Scan library for Fixed-Layout EPUBs (Comics, Manga, …)\n'
            'Erzeugt/pflegt die Spalte #fixed_layout (Ja/Nein).'
        )
        self.qaction.triggered.connect(self._on_click)

        # Column wird erst beim ersten Klick angelegt (genesis() ist zu früh,
        # da die Bibliothek dann noch nicht geladen ist)
        self._column_ensured = False

        # Connect auto-scan hook for newly imported books
        try:
            model = self.gui.library_view.model()
            model.data_added.connect(self._on_books_added)
        except Exception:
            pass

    def _set_icon(self):
        p1 = ('M4 6H2v14c0 1.1.9 2 2 2h14v-2H4V6zm16-4H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 '
              '2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H8V4h12v12z')
        p2 = 'M10 9h8v2h-8zm0 3h4v2h-4zm0-6h8v2h-8z'
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg"'
            ' width="24" height="24" viewBox="0 0 24 24">'
            f'<path fill="#555" d="{p1}"/>'
            f'<path fill="#888" d="{p2}"/>'
            '</svg>'
        )
        pm = QPixmap()
        pm.loadFromData(svg.encode())
        self.qaction.setIcon(QIcon(pm))

    # ── Column management ──────────────────────────────────────────────

    def _ensure_column(self):
        """Create #fixed_layout custom column if it doesn't exist.

        Safe to call at any time — returns silently if library isn't ready
        or column already exists.
        """
        try:
            db = self.gui.current_db
            if db is None:
                return
            fm = db.new_api.field_metadata
            if '#fixed_layout' in fm:
                self._column_ensured = True
                return
            db.new_api.create_custom_column(COLUMN_LABEL, COLUMN_NAME, COLUMN_TYPE, False)
            self._column_ensured = True
        except Exception as e:
            print(f'FlePubDetect: could not create column: {e}')

    def _get_column_id(self):
        """Return the custom column numeric ID, or None."""
        try:
            fm = self.gui.current_db.new_api.field_metadata
            if '#fixed_layout' in fm:
                return fm['#fixed_layout']['id']
            return None
        except Exception:
            return None

    def _write_results(self, results):
        """Write {book_id: 0|1} results to the custom column.

        Uses direct backend SQL (faster, avoids Calibre cache issues).
        Then refreshes the GUI view.
        """
        cc_id = self._get_column_id()
        if cc_id is None:
            return

        db = self.gui.current_db
        conn = db.backend.conn
        table = f'custom_column_{cc_id}'

        # Batch delete + insert
        conn.execute(f'DELETE FROM {table}')
        for bid, val in results.items():
            conn.execute(f'INSERT INTO {table} (book, value) VALUES (?, ?)', (bid, val))

        # Refresh the library view so the column updates immediately
        try:
            self.gui.library_view.model().refresh()
        except Exception:
            pass

    # ── Scan logic ─────────────────────────────────────────────────────

    def _scan_books(self, book_ids, progress_callback=None):
        """Scan a set of book IDs for fixed-layout. Returns {id: 0|1}."""
        db = self.gui.current_db
        lib_path = self.gui.library_path
        results = {}

        for idx, bid in enumerate(book_ids):
            if progress_callback:
                progress_callback(idx, bid)

            path = db.new_api.field_for('path', bid)
            if not path:
                results[bid] = 0
                continue

            dirpath = os.path.join(lib_path, path)
            if not os.path.isdir(dirpath):
                results[bid] = 0
                continue

            epubs = [f for f in os.listdir(dirpath) if f.endswith('.epub')]
            if not epubs:
                results[bid] = 0
                continue

            is_flepub, _, _ = check_flepub(os.path.join(dirpath, epubs[0]))
            results[bid] = 1 if is_flepub else 0

        return results

    def _do_scan_all(self):
        """Scan all EPUBs in the library."""
        self._ensure_column()
        db = self.gui.current_db

        # Collect EPUB book IDs
        all_ids = list(db.new_api.all_book_ids())
        epub_ids = []
        for bid in all_ids:
            fmts = db.new_api.field_for('formats', bid)
            if fmts and 'EPUB' in fmts:
                epub_ids.append(bid)

        if not epub_ids:
            info_dialog(self.gui, 'Keine EPUBs',
                        'Keine EPUBs in der Bibliothek gefunden.', show=True)
            return

        # Progress dialog
        from calibre.gui2.dialogs.progress import ProgressDialog
        pd = ProgressDialog(
            'Fixed-Layout Scan',
            'Scanne EPUBs auf Fixed-Layout…',
            max=len(epub_ids), parent=self.gui
        )
        pd.show()

        lib_path = self.gui.library_path
        results = {}
        flepub_count = 0

        was_cancelled = False
        for idx, bid in enumerate(epub_ids):
            if pd._canceled():
                was_cancelled = True
                break
            pd.set_value(idx)

            mi = db.new_api.get_metadata(bid)
            title = mi.title if mi else f'ID {bid}'
            pd.set_msg(f'[{idx+1}/{len(epub_ids)}] {title[:60]}')

            path = db.new_api.field_for('path', bid)
            if not path:
                results[bid] = 0
                continue

            dirpath = os.path.join(lib_path, path)
            if not os.path.isdir(dirpath):
                results[bid] = 0
                continue

            epubs = [f for f in os.listdir(dirpath) if f.endswith('.epub')]
            if not epubs:
                results[bid] = 0
                continue

            is_flepub, sigs, _ = check_flepub(os.path.join(dirpath, epubs[0]))
            results[bid] = 1 if is_flepub else 0
            if is_flepub:
                flepub_count += 1

        pd.close()
        self._write_results(results)

        if was_cancelled:
            info_dialog(
                self.gui, 'Scan abgebrochen',
                f'Scan wurde abgebrochen.\n'
                f'{flepub_count} Fixed-Layout EPUBs bisher erkannt.\n\n'
                'Einfach nochmal klicken, um fortzufahren.',
                show=True
            )
        else:
            msg = QMessageBox(self.gui)
            msg.setWindowTitle('Fixed-Layout Scan')
            msg.setText(
                f'<b>{flepub_count}</b> Fixed-Layout EPUBs erkannt<br>'
                f'<b>{len(results) - flepub_count}</b> normale EPUBs'
            )
            msg.setInformativeText(
                'Filter: <code>#fixed_layout:true</code>  (Ja/Nein-Spalte)'
            )
            msg.setIcon(QMessageBox.Information)
            msg.setStandardButtons(QMessageBox.Ok)
            msg.show()

    # ── Import hook ────────────────────────────────────────────────────

    def _on_books_added(self, rows):
        """Auto-scan newly imported books."""
        if not rows:
            return

        try:
            db = self.gui.current_db
            # rows is a list of (row_index, book_id) tuples from the model
            new_ids = set()
            for row in rows:
                if isinstance(row, (list, tuple)) and len(row) >= 2:
                    new_ids.add(row[1])
                elif isinstance(row, int):
                    new_ids.add(row)

            if not new_ids:
                return

            # Filter to EPUBs only
            epub_ids = []
            for bid in new_ids:
                fmts = db.new_api.field_for('formats', bid)
                if fmts and 'EPUB' in fmts:
                    epub_ids.append(bid)

            if not epub_ids:
                return

            results = self._scan_books(epub_ids)
            if results:
                self._write_results(results)
        except Exception:
            pass  # silent on import

    # ── Action callbacks ───────────────────────────────────────────────

    def location_selected(self, loc):
        pass

    def _on_click(self, *args):
        self._do_scan_all()
