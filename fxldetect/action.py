#!/usr/bin/env python3
"""
FXLDetect — Calibre Action Plugin

Detects Fixed-Layout (FXL) EPUBs — comics, manga, picture books —
via OPF metadata and content analysis. Maintains a user-configurable
Yes/No custom column.

Usage:
  - Toolbar button: scan entire library
  - Auto-scan after import (via data_added signal)
  - Column name configurable via Preferences → Plugins → FXLDetect

License: MIT
"""

import os

from calibre.gui2 import info_dialog
from calibre.gui2.actions import InterfaceAction
from PyQt5.Qt import QApplication, QMessageBox

# Import detection logic
try:
    from calibre_plugins.fxldetect.detection import check_fxl
except ImportError:
    from detection import check_fxl

from calibre_plugins.fxldetect.config import get_config, show_config_dialog


class FXLDetectAction(InterfaceAction):
    name = 'FXLDetect'
    action_spec = ('FXL Scan', None, 'Scan library for FXL EPUBs', None)
    action_type = 'global'

    # ── Column config (from plugin prefs) ───────────────────────────────

    @property
    def _col_label(self):
        return get_config()['column_label']

    @property
    def _col_name(self):
        return get_config()['column_name']

    @property
    def _col_key(self):
        return f'#{self._col_label}'

    # ── Genesis ─────────────────────────────────────────────────────────

    def genesis(self):
        self.qaction.setText('FXL Scan')
        self.qaction.setToolTip(
            'Scan library for Fixed-Layout EPUBs (Comics, Manga, …)\n'
            f'Pflegt Spalte #{self._col_label} (Ja/Nein).'
        )
        self.qaction.triggered.connect(self._on_click)

        try:
            model = self.gui.library_view.model()
            model.data_added.connect(self._on_books_added)
        except Exception:
            pass

    # ── Column management ───────────────────────────────────────────────

    def _ensure_column(self):
        """Check if the configured column exists.

        Handles backward-compat: detects old #fixed_layout column and
        migrates the config to use it.
        Returns True if column exists, False otherwise.
        """
        try:
            db = self.gui.current_db
            if db is None:
                return False
            fm = db.new_api.field_metadata

            # Backward compat: detect old #fixed_layout column
            if '#fixed_layout' in fm and self._col_key != '#fixed_layout':
                print('FXLDetect: using existing #fixed_layout column')
                cfg = get_config()
                cfg['column_label'] = 'fixed_layout'
                cfg['column_name'] = 'FXL (Fixed Layout)'

            if self._col_key in fm:
                return True

            # Fallback: check raw SQL (field_metadata cache can be stale)
            conn = db.backend.conn
            row = conn.execute(
                'SELECT id FROM custom_columns WHERE label = ?',
                (self._col_label,)
            ).fetchone()
            return row is not None
        except Exception as e:
            print(f'FXLDetect: _ensure_column: {e}')
            return False

    def _ask_and_create_column(self):
        """Show a dialog asking for the column name, then create it.

        Returns True if the column was created, False if the user cancelled.
        """
        if not show_config_dialog(self.gui):
            return False

        db = self.gui.current_db
        if db is None:
            return False

        try:
            db.new_api.create_custom_column(
                self._col_label, self._col_name, 'bool', False
            )
            # Verify via raw SQL (field_metadata cache is stale after create)
            conn = db.backend.conn
            row = conn.execute(
                'SELECT id FROM custom_columns WHERE label = ?',
                (self._col_label,)
            ).fetchone()
            if row is None:
                raise RuntimeError(f'Column #{self._col_label} was not created')
            return True
        except Exception as e:
            print(f'FXLDetect: could not create column: {e}')
            info_dialog(
                self.gui, 'Error',
                f'Column could not be created:\n{e}',
                show=True
            )
            return False

    def _get_column_id(self):
        """Find column ID via field_metadata or raw SQL fallback."""
        try:
            fm = self.gui.current_db.new_api.field_metadata
            if self._col_key in fm:
                return fm[self._col_key]['id']
        except Exception:
            pass
        # Fallback: raw SQL (works even if field_metadata cache is stale)
        try:
            conn = self.gui.current_db.backend.conn
            row = conn.execute(
                'SELECT id FROM custom_columns WHERE label = ?',
                (self._col_label,)
            ).fetchone()
            return row[0] if row else None
        except Exception:
            return None

    def _write_results(self, results):
        try:
            cc_id = self._get_column_id()
            if cc_id is None:
                return
            db = self.gui.current_db
            conn = db.backend.conn
            table = f'custom_column_{cc_id}'
            conn.execute(f'DELETE FROM {table}')
            for bid, val in results.items():
                conn.execute(
                    f'INSERT INTO {table} (book, value) VALUES (?, ?)',
                    (bid, val)
                )
            try:
                self.gui.library_view.model().refresh()
            except Exception:
                pass
        except Exception as e:
            print(f'FXLDetect: write error: {e}')

    # ── Scan logic ──────────────────────────────────────────────────────

    def _scan_books(self, book_ids, progress_callback=None):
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
            is_fxl, _, _ = check_fxl(os.path.join(dirpath, epubs[0]))
            results[bid] = 1 if is_fxl else 0
        return results

    def _do_scan_all(self):
        db = self.gui.current_db

        # Ensure column exists — ask user if not
        if not self._ensure_column():
            if not self._ask_and_create_column():
                return  # user cancelled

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

        from calibre.gui2.dialogs.progress import ProgressDialog
        pd = ProgressDialog(
            'FXL Scan', 'Scanne EPUBs auf Fixed-Layout…',
            max=len(epub_ids), parent=self.gui
        )
        pd.show()

        lib_path = self.gui.library_path
        results = {}
        fxl_count = 0
        was_cancelled = False

        for idx, bid in enumerate(epub_ids):
            if pd.canceled:
                was_cancelled = True
                break
            pd.set_value(idx)
            QApplication.processEvents()

            mi = db.new_api.get_metadata(bid)
            title = mi.title if mi else f'ID {bid}'
            pd.set_msg(f'[{idx+1}/{len(epub_ids)}] {title[:60]}')
            QApplication.processEvents()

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
            is_fxl, _, _ = check_fxl(os.path.join(dirpath, epubs[0]))
            results[bid] = 1 if is_fxl else 0
            if is_fxl:
                fxl_count += 1

        pd.close()
        self._write_results(results)

        if was_cancelled:
            info_dialog(
                self.gui, 'Scan abgebrochen',
                f'Scan wurde abgebrochen.\n'
                f'{fxl_count} FXL EPUBs bisher erkannt.\n\n'
                'Einfach nochmal klicken, um fortzufahren.',
                show=True
            )
        else:
            msg = QMessageBox(self.gui)
            msg.setWindowTitle('FXL Scan')
            msg.setText(
                f'<b>{fxl_count}</b> FXL EPUBs erkannt<br>'
                f'<b>{len(results) - fxl_count}</b> reflowable EPUBs'
            )
            msg.setInformativeText(
                f'Filter: <code>#{self._col_label}:true</code>  '
                '(Ja/Nein-Spalte)'
            )
            msg.setIcon(QMessageBox.Information)
            msg.setStandardButtons(QMessageBox.Ok)
            msg.exec_()

    # ── Import hook ─────────────────────────────────────────────────────

    def _on_books_added(self, rows):
        if not rows:
            return
        try:
            db = self.gui.current_db
            new_ids = set()
            for row in rows:
                if isinstance(row, (list, tuple)) and len(row) >= 2:
                    new_ids.add(row[1])
                elif isinstance(row, int):
                    new_ids.add(row)
            if not new_ids:
                return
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
            pass

    # ── Callbacks ───────────────────────────────────────────────────────

    def location_selected(self, loc):
        pass

    def _on_click(self, *args):
        try:
            self._do_scan_all()
        except Exception as e:
            import traceback
            print(f'FXLDetect: scan failed: {e}')
            traceback.print_exc()
            msg = QMessageBox(self.gui)
            msg.setWindowTitle('FXL Scan')
            msg.setText('Fehler beim Scannen')
            msg.setInformativeText(str(e))
            msg.setIcon(QMessageBox.Critical)
            msg.setStandardButtons(QMessageBox.Ok)
            msg.exec_()
