"""
Configuration dialog for FXLDetect.

Allows the user to choose which custom column to use for FXL detection.

Used in two contexts:
1. Preferences → Plugins → FXLDetect → Anpassen (no own buttons — Calibre adds them)
2. First-scan dialog (wrapped in a standalone QDialog with buttons)
"""

try:
    from calibre_plugins.fxldetect.localization import _
except ImportError:
    from localization import _
from PyQt5.Qt import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget


def get_config():
    """Return the JSONConfig object for this plugin."""
    from calibre.utils.config import JSONConfig
    c = JSONConfig('plugins/fxldetect')
    c.defaults['column_label'] = 'fxl'
    c.defaults['column_name'] = 'FXL (Fixed Layout)'
    c.defaults['column_type'] = 'bool'
    return c


class ConfigWidget(QWidget):
    """Configuration widget (no own buttons — Calibre adds them via Preferences)."""

    def __init__(self, plugin_action=None):
        QWidget.__init__(self)
        self.plugin_action = plugin_action
        self.config = get_config()

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(_(
            'Choose the custom column that FXLDetect should use.\n'
            'The column will be created on first scan.'
        )))

        form = QFormLayout()
        self.label_edit = QLineEdit(self.config['column_label'])
        self.label_edit.setPlaceholderText('e.g. fxl')
        form.addRow(_('Column label:'), self.label_edit)

        self.name_edit = QLineEdit(self.config['column_name'])
        self.name_edit.setPlaceholderText('e.g. FXL (Fixed Layout)')
        form.addRow(_('Column name:'), self.name_edit)
        layout.addLayout(form)

        layout.addWidget(QLabel(_(
            'The label is the internal name (e.g. #fxl).\n'
            'The name appears in the column header.\n'
            'Filter in Calibre: <label>:true  (e.g. #fxl:true)'
        )))

    def accept(self):
        """Called by Calibre when OK is clicked in Preferences, or manually."""
        label = self.label_edit.text().strip()
        name = self.name_edit.text().strip()
        if not label:
            from calibre.gui2 import error_dialog
            error_dialog(self, _('Error'),
                         _('Column label cannot be empty.'),
                         show=True)
            return False
        if not name:
            name = label
        self.config['column_label'] = label
        self.config['column_name'] = name
        return True


def show_config_dialog(parent=None):
    """Show the config as a standalone dialog with OK/Cancel.

    Used on first scan when no column exists yet.
    Returns True if user confirmed, False if cancelled.
    """
    dialog = QDialog(parent)
    dialog.setWindowTitle(_('FXLDetect -- Column Setup'))
    dialog.setMinimumWidth(400)

    layout = QVBoxLayout(dialog)
    widget = ConfigWidget()
    layout.addWidget(widget)

    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False

    return widget.accept()
