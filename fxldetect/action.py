#!/usr/bin/env python3
"""
FXLDetect — Calibre Action Plugin

Detects Fixed-Layout (FXL) EPUBs — comics, manga, picture books —
via OPF metadata and content analysis. Maintains a user-configurable
Yes/No custom column.

Usage:
  - Toolbar button: scan entire library
  - Auto-scan after import (via data_added signal)
  - Column name configurable via Preferences -> Plugins -> FXLDetect

License: MIT
"""

import os
import traceback

from calibre.gui2 import info_dialog
from calibre.gui2.actions import InterfaceAction
from PyQt5.Qt import QApplication, QMessageBox

try:
    from calibre_plugins.fxldetect.detection import check_fxl
except ImportError:
    from detection import check_fxl

from calibre_plugins.fxldetect.config import get_config, show_config_dialog
from calibre_plugins.fxldetect.localization import _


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
        self.qaction.setText(_('FXL Scan'))
        self.qaction.setToolTip(_(
            'Scan library for Fixed-Layout EPUBs (Comics, Manga, ...)\n'
            'Uses column #{label} (Yes/No).',
            label=self._col_label
        ))
        self.qaction.triggered.connect(self._on_click)

        # Icon aus dem Plugin-ZIP (images/page.png)
        try:
            from calibre_plugins.fxldetect import _load_icon
            icon = _load_icon()
        except ImportError:
            icon = None
        if icon is not None and not icon.isNull():
            self.qaction.setIcon(icon)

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
                self.gui, _('Error'),
                _('Column could not be created:\n{msg}', msg=str(e)),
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
            if not isinstance(cc_id, int) or cc_id <= 0:
                print(f'FXLDetect: invalid column ID: {cc_id!r}')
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
            traceback.print_exc()

    # ── Scan logic ──────────────────────────────────────────────────────

    def _scan_books(self, book_ids, progress_callback=None):
        """Scan a list of book IDs for FXL. Returns {book_id: 0|1}.

        If progress_callback is provided, it is called as
        progress_callback(current_index, book_id) after each book.
        """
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

        # Ensure column exists -- ask user if not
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
            info_dialog(self.gui, _('No EPUBs'),
                        _('No EPUBs found in the library.'), show=True)
            return

        # Disable button during scan -- processEvents() can trigger
        # re-entrancy if the user clicks again.
        self.qaction.setEnabled(False)

        from calibre.gui2.dialogs.progress import ProgressDialog
        pd = ProgressDialog(
            'FXL Scan', _('Scanning EPUBs for Fixed-Layout...'),
            max=len(epub_ids), parent=self.gui
        )
        pd.show()

        was_cancelled = [False]
        results = {}

        def on_progress(idx, bid):
            if pd.canceled:
                was_cancelled[0] = True
                return
            pd.set_value(idx)
            QApplication.processEvents()

            mi = db.new_api.get_metadata(bid)
            title = mi.title if mi else f'ID {bid}'
            pd.set_msg(f'[{idx+1}/{len(epub_ids)}] {title[:60]}')
            QApplication.processEvents()

        try:
            results = self._scan_books(epub_ids, progress_callback=on_progress)
        finally:
            self.qaction.setEnabled(True)
            pd.close()

        fxl_count = sum(1 for v in results.values() if v)
        self._write_results(results)

        if was_cancelled[0]:
            info_dialog(
                self.gui, _('Scan cancelled'),
                _('Scan was cancelled.\n'
                  '{count} FXL EPUBs found so far.\n\n'
                  'Click again to continue.',
                  count=fxl_count),
                show=True
            )
        else:
            msg = QMessageBox(self.gui)
            msg.setWindowTitle(_('FXL Scan'))
            msg.setText(
                _('{fxl} FXL EPUBs found', fxl=fxl_count) + '<br>'
                + _('{other} reflowable EPUBs', other=len(results) - fxl_count)
            )
            msg.setInformativeText(
                _('Filter: {filter}  (Yes/No column)',
                  filter=f'<code>#{self._col_label}:true</code>')
            )
            msg.setIcon(QMessageBox.Information)
            msg.setStandardButtons(QMessageBox.Ok)
            msg.exec()

    # ── Import hook ─────────────────────────────────────────────────────

    def _on_books_added(self, rows):
        if not rows:
            return
        try:
            db = self.gui.current_db
            if db is None:
                return

            # Ensure column exists before trying to write results
            if not self._ensure_column():
                return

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
            traceback.print_exc()

    # ── Callbacks ───────────────────────────────────────────────────────

    def location_selected(self, loc):
        pass

    def _on_click(self, *args):
        try:
            self._do_scan_all()
        except Exception as e:
            print(f'FXLDetect: scan failed: {e}')
            traceback.print_exc()
            msg = QMessageBox(self.gui)
            msg.setWindowTitle('FXL Scan')
            msg.setText(_('Scan failed'))
            msg.setInformativeText(str(e))
            msg.setIcon(QMessageBox.Critical)
            msg.setStandardButtons(QMessageBox.Ok)
            msg.exec()
