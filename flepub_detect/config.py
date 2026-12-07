"""
Configuration dialog for FlePubDetect.

Allows the user to choose which custom column to use for FXL detection.
"""

from PyQt5.Qt import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout


def get_config():
    """Return the JSONConfig object for this plugin."""
    from calibre.utils.config import JSONConfig
    c = JSONConfig('plugins/flepub_detect')
    c.defaults['column_label'] = 'fxl'
    c.defaults['column_name'] = 'FXL (Fixed Layout)'
    c.defaults['column_type'] = 'bool'
    return c


class ConfigWidget(QDialog):
    """Configuration dialog shown via Preferences → Plugins."""

    def __init__(self, plugin_action=None):
        QDialog.__init__(self)
        self.plugin_action = plugin_action
        self.config = get_config()

        self.setWindowTitle('FlePubDetect — Einstellungen')
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            'Wähle die Custom Column, die FlePubDetect verwenden soll.\n'
            'Die Spalte wird beim ersten Scan automatisch angelegt,\n'
            'falls sie noch nicht existiert.'
        ))

        form = QFormLayout()

        self.label_edit = QLineEdit(self.config['column_label'])
        self.label_edit.setPlaceholderText('z.B. fxl')
        form.addRow('Spalten-Label:', self.label_edit)

        self.name_edit = QLineEdit(self.config['column_name'])
        self.name_edit.setPlaceholderText('z.B. FXL (Fixed Layout)')
        form.addRow('Spalten-Name:', self.name_edit)

        layout.addLayout(form)

        layout.addWidget(QLabel(
            'Hinweis: Das Label ist der interne Name (z.B. #fxl).\n'
            'Der Name wird in der Spaltenüberschrift angezeigt.\n'
            'Filter in Calibre: <label>:true  (z.B. #fxl:true)'
        ))

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def accept(self):
        label = self.label_edit.text().strip()
        name = self.name_edit.text().strip()
        if not label:
            from calibre.gui2 import error_dialog
            error_dialog(self, 'Fehler',
                         'Das Spalten-Label darf nicht leer sein.',
                         show=True)
            return
        if not name:
            name = label
        self.config['column_label'] = label
        self.config['column_name'] = name
        QDialog.accept(self)
