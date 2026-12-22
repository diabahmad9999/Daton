from ui_csv import Ui_MainWindow
from PySide6.QtGui import QAction, QColor, QFont, QBrush, QIcon, QPixmap
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import *
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrintPreviewDialog
from PySide6.QtWidgets import QStyledItemDelegate
import _csv as csv_module
import os
import re
import ast
import tempfile
import sys
from datetime import datetime

MARKDOWN_MARKERS = "※⁂‽‸§¶⌑◈🜦"
MARKDOWN_FORMAT_MARKERS = "※⁂‽‸§¶⌑◈"


def resource_path(relative_path):
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


class MarkdownCellDelegate(QStyledItemDelegate):
    def __init__(self, table, owner):
        super().__init__(table)
        self.owner = owner

    def displayText(self, value, locale):
        if not isinstance(value, str):
            return super().displayText(value, locale)
        formula = self.owner.extract_formula(value)
        if formula is not None:
            return self.owner.evaluate_formula(formula)
        return value.translate(str.maketrans("", "", MARKDOWN_MARKERS))

    def setEditorData(self, editor, index):
        value = index.data(Qt.EditRole)
        if isinstance(value, str):
            formula = self.owner.extract_formula(value)
            if formula is not None:
                editor.setText(formula)
                return
            editor.setText(
                value.translate(str.maketrans("", "", MARKDOWN_MARKERS))
            )
            return
        super().setEditorData(editor, index)

    def setModelData(self, editor, model, index):
        entered_text = editor.text()
        entered_text = entered_text.translate(
            str.maketrans("", "", MARKDOWN_MARKERS)
        )

        old_text = model.data(index, Qt.EditRole)
        if not isinstance(old_text, str):
            old_text = ""

        existing_format_markers = "".join(
            character
            for character in old_text
            if character in MARKDOWN_FORMAT_MARKERS
        )

        if self.owner.extract_formula(old_text) is not None:
            new_text = f"{existing_format_markers}🜦{entered_text}🜦"
        else:
            new_text = entered_text + existing_format_markers

        model.setData(index, new_text, Qt.EditRole)


class Editor(QMainWindow, Ui_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.table = self.tableWidget
        self.table.setItemDelegate(MarkdownCellDelegate(self.table, self))
        self.table.setRowCount(100)
        self.table.setColumnCount(26)
        self.current_file = None
        self.undo_stack = []
        self.redo_stack = []
        self.applying_change = False
        self._formula_evaluating = set()
        self.item_text = {}
        self.unsaved_changes = False

        for column in range(26):
            letter = chr(ord("A") + column)
            self.table.setHorizontalHeaderItem(column, QTableWidgetItem(letter))

        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.itemChanged.connect(self.record_change)
        self.actionNew_File.triggered.connect(self.new_file)
        self.actionUndo.triggered.connect(self.undo)
        self.actionRedo.triggered.connect(self.redo)
        self.actionOpen_File.triggered.connect(self.open_csv)
        self.actionSave.triggered.connect(self.save_csv)
        self.actionSave_As.triggered.connect(self.save_csv_as)
        self.actionMath.triggered.connect(self.run_math)
        self.actionAdd.triggered.connect(self.add_rows_or_columns)
        self.actionRemove.triggered.connect(self.remove_rows_or_columns)
        self.actionInsert_Date.triggered.connect(self.insert_date)
        self.actionInsert_Time.triggered.connect(self.insert_time)
        self.create_format_actions()
        self.actionUndo.setEnabled(False)
        self.actionRedo.setEnabled(False)
        self.update_saved_state()

    def update_saved_state(self):
        name = os.path.basename(self.current_file) if self.current_file else "Untitled"
        title = f"{name}* -- Daton" if self.unsaved_changes else f"{name} -- Daton"
        self.setWindowTitle(title)
        if self.unsaved_changes:
            self.statusBar().showMessage("Unsaved changes")
        else:
            self.statusBar().showMessage("Saved")

    @staticmethod
    def extract_formula(text):
        if not isinstance(text, str):
            return None
        cleaned = text.translate(
            str.maketrans("", "", MARKDOWN_FORMAT_MARKERS)
        )
        if cleaned.startswith("🜦") and cleaned.endswith("🜦") and len(cleaned) > 2:
            return cleaned[1:-1]
        return None

    def create_format_actions(self):
        self.format_actions = {}
        definitions = (
            ("Bold", "‽", "Ctrl+B", "bold.png"),
            ("Italic", "‸", "Ctrl+I", "italic.png"),
            ("Underline", "§", "Ctrl+U", "underline.png"),
            ("Strikethrough", "⌑", "Ctrl+Shift+X", "strikethrough.png"),
        )

        self.menuFormat = self.menuBar().addMenu("Format")
        for label, marker, shortcut, icon_name in definitions:
            action = QAction(label, self)
            action.setShortcut(QKeySequence(shortcut))
            action.setToolTip(f"Toggle {label.lower()} markdown marker")
            action.setIcon(QIcon(resource_path(os.path.join("images", icon_name))))
            action.triggered.connect(
                lambda _checked=False, value=marker: self.toggle_marker(value)
            )
            self.format_actions[marker] = action
            self.menuFormat.addAction(action)

        orange_action = QAction("Orange", self)
        orange_action.setShortcut(QKeySequence("Ctrl+Shift+O"))
        orange_action.setToolTip("Toggle orange markdown marker")
        orange_action.triggered.connect(
            lambda _checked=False: self.toggle_marker("◈")
        )
        self.format_actions["◈"] = orange_action
        self.menuFormat.addAction(orange_action)

        for marker in ("‽", "‸", "§", "⌑"):
            self.toolBar.addAction(self.format_actions[marker])

        color_presets = (
            ("None", "", QColor("#FFFFFF")),
            ("Red", "※", QColor("#FF0000")),
            ("Blue", "⁂", QColor("#0000FF")),
            ("Green", "¶", QColor("#00FF00")),
            ("Orange", "◈", QColor("#FF8000")),
            ("Pink", "◈⁂", QColor("#FF80FF")),
            ("Yellow", "◈¶", QColor("#FFFF80")),
            ("Cyan", "⁂¶", QColor("#00FFFF")),
            ("White", "◈⁂¶", QColor("#FFFFFF")),
        )

        self.colorsMenu = self.menuFormat.addMenu("Colors")
        self.colorsCombo = QComboBox(self)
        self.colorsCombo.setObjectName("colorsCombo")
        self.colorsCombo.setToolTip("Apply a cell background color")

        placeholder_icon = QPixmap(16, 16)
        placeholder_icon.fill(Qt.transparent)
        self.colorsCombo.addItem(QIcon(placeholder_icon), "Colors")

        for label, markers, color in color_presets:
            icon_pixmap = QPixmap(16, 16)
            icon_pixmap.fill(color)
            icon = QIcon(icon_pixmap)

            if label == "None":
                action = QAction(icon, "Remove Color", self)
                action.triggered.connect(
                    lambda _checked=False: self.apply_color_markers("")
                )
                self.colorsMenu.addAction(action)
            elif markers:
                action = QAction(icon, label, self)
                action.triggered.connect(
                    lambda _checked=False, value=markers: self.apply_color_markers(value)
                )
                self.colorsMenu.addAction(action)

            if label != "None":
                self.colorsCombo.addItem(icon, label)

        self.colorsCombo.activated.connect(self.apply_combo_color)
        self.colorsCombo.setCurrentIndex(0)
        self.toolBar.addSeparator()
        self.toolBar.addWidget(self.colorsCombo)

    def apply_combo_color(self, index):
        presets = (
            ("Red", "※"),
            ("Blue", "⁂"),
            ("Green", "¶"),
            ("Orange", "◈"),
            ("Pink", "◈⁂"),
            ("Yellow", "◈¶"),
            ("Cyan", "⁂¶"),
            ("White", "◈⁂¶"),
        )
        if 1 <= index <= len(presets):
            self.apply_color_markers(presets[index - 1][1])
        self.colorsCombo.setCurrentIndex(0)

    def apply_color_markers(self, markers):
        ranges = self.table.selectedRanges()
        selected_items = []
        if ranges:
            for selected in ranges:
                for row in range(selected.topRow(), selected.bottomRow() + 1):
                    for column in range(selected.leftColumn(), selected.rightColumn() + 1):
                        item = self.table.item(row, column)
                        if item is not None:
                            selected_items.append(item)
        elif self.table.currentItem() is not None:
            selected_items.append(self.table.currentItem())

        for item in selected_items:
            text = item.text()
            existing_markers = "".join(
                character
                for character in text
                if character in ("※", "⁂", "¶", "◈")
            )
            existing_marker_set = set(existing_markers)
            marker_set = set(markers)

            for color_marker in ("※", "⁂", "¶", "◈"):
                text = text.replace(color_marker, "")

            if markers and marker_set == existing_marker_set:
                text += ""
            else:
                text += markers
            self.set_item_text(item.row(), item.column(), text)

    def apply_markdown_format(self, item):
        text = item.text()

        red = "※" in text
        blue = "⁂" in text
        green = "¶" in text
        orange = "◈" in text
        if red or blue or green or orange:
            r = 255 if (red or orange) else 0
            g = 255 if green else 128 if orange else 0
            b = 255 if blue else 0
            if red:
                g = 0
                b = 0
            item.setBackground(
                QColor(r, g, b)
            )
        else:
            item.setBackground(QBrush())

        font = item.font()
        font.setBold("‽" in text)
        font.setItalic("‸" in text)
        font.setUnderline("§" in text)
        font.setStrikeOut("⌑" in text)
        item.setFont(font)

    def toggle_marker(self, marker):
        ranges = self.table.selectedRanges()
        selected_items = []
        if ranges:
            for selected in ranges:
                for row in range(selected.topRow(), selected.bottomRow() + 1):
                    for column in range(selected.leftColumn(), selected.rightColumn() + 1):
                        item = self.table.item(row, column)
                        if item is not None:
                            selected_items.append(item)
        elif self.table.currentItem() is not None:
            selected_items.append(self.table.currentItem())

        for item in selected_items:
            text = item.text()
            if marker in text:
                new_text = text.replace(marker, "")
            else:
                new_text = text + marker
            row = item.row()
            column = item.column()
            self.set_item_text(row, column, new_text)

    def mark_dirty(self):
        if self.unsaved_changes:
            return
        self.unsaved_changes = True
        self.update_saved_state()

    def mark_saved(self):
        self.unsaved_changes = False
        self.update_saved_state()

    def confirm_discard_changes(self):
        if not self.unsaved_changes:
            return True
        answer = QMessageBox.question(
            self,
            "Unsaved Changes",
            "This document has unsaved changes. Discard them?",
            QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Discard

    def closeEvent(self, event):
        if not self.unsaved_changes:
            event.accept()
            return

        answer = QMessageBox.question(
            self,
            "Unsaved Changes",
            "This document has unsaved changes.",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            event.ignore()
        elif answer == QMessageBox.StandardButton.Save:
            if self.save_csv():
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()

    def new_file(self):
        if not self.confirm_discard_changes():
            return
        self.applying_change = True
        try:
            self.table.clearContents()
            self.table.setRowCount(100)
            self.table.setColumnCount(26)
            for column in range(26):
                letter = chr(ord("A") + column)
                self.table.setHorizontalHeaderItem(column, QTableWidgetItem(letter))
        finally:
            self.applying_change = False

        self.current_file = None
        self.item_text = {}
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.update_history_actions()
        self.mark_saved()

    def insert_current_value(self, value):
        ranges = self.table.selectedRanges()
        if ranges:
            for selected in ranges:
                for row in range(selected.topRow(), selected.bottomRow() + 1):
                    for column in range(selected.leftColumn(), selected.rightColumn() + 1):
                        self.set_item_text(row, column, value)
            return

        row = self.table.currentRow()
        column = self.table.currentColumn()
        self.set_item_text(row, column, value)

    def insert_date(self):
        self.insert_current_value(datetime.now().strftime("%Y-%m-%d"))

    def insert_time(self):
        self.insert_current_value(datetime.now().strftime("%H:%M:%S"))

    def record_change(self, item):
        if self.applying_change:
            return

        row = item.row()
        column = item.column()
        key = (row, column)
        old_text = self.item_text.get(key, "")
        new_text = item.text()
        if old_text == new_text:
            return

        self.undo_stack.append((row, column, old_text, new_text))
        self.redo_stack.clear()
        self.item_text[key] = new_text
        self.apply_markdown_format(item)
        self.recompute_formula_cells()
        self.update_history_actions()
        self.mark_dirty()

    def set_item_text(self, row, column, text):
        self.applying_change = True
        try:
            item = self.table.item(row, column)
            if item is None:
                item = QTableWidgetItem(text)
                self.table.setItem(row, column, item)
            else:
                item.setText(text)
            self.apply_markdown_format(item)
            self.item_text[(row, column)] = text
            self.recompute_formula_cells()
        finally:
            self.applying_change = False
        self.mark_dirty()

    def undo(self):
        if not self.undo_stack:
            return
        row, column, old_text, new_text = self.undo_stack.pop()
        self.set_item_text(row, column, old_text)
        self.redo_stack.append((row, column, old_text, new_text))
        self.update_history_actions()

    def redo(self):
        if not self.redo_stack:
            return
        row, column, old_text, new_text = self.redo_stack.pop()
        self.set_item_text(row, column, new_text)
        self.undo_stack.append((row, column, old_text, new_text))
        self.update_history_actions()

    def update_history_actions(self):
        self.actionUndo.setEnabled(bool(self.undo_stack))
        self.actionRedo.setEnabled(bool(self.redo_stack))

    def choose_row_or_column(self, title):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        layout = QFormLayout(dialog)

        kind = QComboBox(dialog)
        kind.addItems(["Rows", "Columns"])
        count = QSpinBox(dialog)
        count.setRange(1, 1000)
        count.setValue(1)

        layout.addRow("Type:", kind)
        layout.addRow("Count:", count)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog,
        )
        layout.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return kind.currentText(), count.value()

    def add_rows_or_columns(self):
        choice = self.choose_row_or_column("Add Rows or Columns")
        if choice is None:
            return
        kind, count = choice
        if kind == "Rows":
            self.table.setRowCount(self.table.rowCount() + count)
        else:
            old_count = self.table.columnCount()
            self.table.setColumnCount(old_count + count)
            for column in range(old_count, old_count + count):
                name = ""
                value = column + 1
                while value:
                    value, remainder = divmod(value - 1, 26)
                    name = chr(ord("A") + remainder) + name
                self.table.setHorizontalHeaderItem(column, QTableWidgetItem(name))
        self.mark_dirty()

    def remove_rows_or_columns(self):
        choice = self.choose_row_or_column("Remove Rows or Columns")
        if choice is None:
            return
        kind, count = choice
        if kind == "Rows":
            current_count = self.table.rowCount()
            if count >= current_count:
                QMessageBox.warning(
                    self,
                    "Cannot Remove All Rows",
                    "Cannot remove all rows. The table must keep at least one row.",
                )
                return
            self.table.setRowCount(current_count - count)
        else:
            current_count = self.table.columnCount()
            if count >= current_count:
                QMessageBox.warning(
                    self,
                    "Cannot Remove All Columns",
                    "Cannot remove all columns. The table must keep at least one column.",
                )
                return
            self.table.setColumnCount(current_count - count)
        self.mark_dirty()

    @staticmethod
    def extract_number(text):
        cleaned = text.translate(str.maketrans("", "", "※⁂‽‸§¶⌑◈"))
        cleaned = cleaned.replace(",", "")

        negative = "-" in cleaned
        numeric_parts = []
        decimal_added = False
        for character in cleaned:
            if character.isascii() and character.isdigit():
                numeric_parts.append(character)
            elif character == "." and not decimal_added:
                numeric_parts.append(character)
                decimal_added = True

        if not numeric_parts:
            return None

        candidate = "".join(numeric_parts)
        if candidate.startswith("."):
            candidate = "0" + candidate
        if candidate.endswith("."):
            candidate = candidate[:-1]
        if not candidate:
            return None

        return float("-" + candidate if negative else candidate)

    @staticmethod
    def column_name(column):
        name = ""
        value = column + 1
        while value:
            value, remainder = divmod(value - 1, 26)
            name = chr(ord("A") + remainder) + name
        return name

    def get_cell_number(self, row, column):
        item = self.table.item(row, column)
        if item is None:
            return None
        text = item.text()
        if self.extract_formula(text) is not None:
            result = self.evaluate_formula(text)
            if result == "NULL":
                return None
            try:
                return float(result)
            except ValueError:
                return None
        return self.extract_number(text)

    def evaluate_formula(self, formula):
        extracted = self.extract_formula(formula)
        expression = (extracted if extracted is not None else formula).strip()
        if not expression:
            return "NULL"
        formula_key = f"🜦{expression}🜦"
        if formula_key in self._formula_evaluating:
            return "NULL"
        self._formula_evaluating.add(formula_key)

        def replace_reference(match):
            column_name = match.group(1)
            row_number = int(match.group(2))
            column = 0
            for letter in column_name:
                column = column * 26 + ord(letter.upper()) - ord("A") + 1
            number = self.get_cell_number(row_number - 1, column - 1)
            if number is None:
                raise ZeroDivisionError
            return str(number)

        try:
            resolved = re.sub(
                r"\b([A-Z]+)([1-9]\d*)\b",
                replace_reference,
                expression,
                flags=re.IGNORECASE,
            )
            tree = ast.parse(resolved, mode="eval")

            def calculate(node):
                if isinstance(node, ast.Expression):
                    return calculate(node.body)
                if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                    return node.value
                if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                    value = calculate(node.operand)
                    return value if isinstance(node.op, ast.UAdd) else -value
                if isinstance(node, ast.BinOp):
                    left = calculate(node.left)
                    right = calculate(node.right)
                    if isinstance(node.op, ast.Add):
                        return left + right
                    if isinstance(node.op, ast.Sub):
                        return left - right
                    if isinstance(node.op, ast.Mult):
                        return left * right
                    if isinstance(node.op, ast.Div):
                        return left / right
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    args = [calculate(arg) for arg in node.args]
                    if node.func.id.lower() == "min" and args:
                        return min(args)
                    if node.func.id.lower() == "max" and args:
                        return max(args)
                raise ValueError

            result = calculate(tree)
            self._formula_evaluating.discard(formula_key)
            if isinstance(result, float) and result.is_integer():
                return str(int(result))
            return f"{result:.10g}"
        except (ArithmeticError, ValueError, SyntaxError, RecursionError):
            self._formula_evaluating.discard(formula_key)
            return "NULL"

    def recompute_formula_cells(self):
        for row in range(self.table.rowCount()):
            for column in range(self.table.columnCount()):
                item = self.table.item(row, column)
                if item is not None:
                    self.apply_markdown_format(item)

    def run_math(self):
        ranges = self.table.selectedRanges()
        if not ranges:
            QMessageBox.information(self, "Math", "Select one or more cells containing numbers.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Math")
        layout = QFormLayout(dialog)

        operation = QComboBox(dialog)
        operation.addItems([
            "Sum",
            "Average",
            "Minimum",
            "Maximum",
            "Product",
            "Difference",
            "Division",
        ])
        target = QLineEdit(dialog)
        target.setPlaceholderText("A1")
        target.setText("A1")

        layout.addRow("Operation:", operation)
        layout.addRow("Insert at:", target)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=dialog,
        )
        layout.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        target_text = target.text().strip().upper()
        match = re.fullmatch(r"([A-Z]+)([1-9]\d*)", target_text)
        if not match:
            QMessageBox.warning(self, "Math", "Enter a valid destination such as A1 or C12.")
            return

        column_name = match.group(1)
        column = 0
        for letter in column_name:
            column = column * 26 + (ord(letter) - ord("A") + 1)
        column -= 1
        row = int(match.group(2)) - 1
        if row >= self.table.rowCount():
            self.table.setRowCount(row + 1)
        if column >= self.table.columnCount():
            self.table.setColumnCount(column + 1)
            for index in range(self.table.columnCount()):
                if self.table.horizontalHeaderItem(index) is None:
                    name = ""
                    value = index + 1
                    while value:
                        value, remainder = divmod(value - 1, 26)
                        name = chr(ord("A") + remainder) + name
                    self.table.setHorizontalHeaderItem(index, QTableWidgetItem(name))

        values = []
        references = []
        for selected in ranges:
            for current_row in range(selected.topRow(), selected.bottomRow() + 1):
                for current_column in range(selected.leftColumn(), selected.rightColumn() + 1):
                    item = self.table.item(current_row, current_column)
                    if item is None or not item.text().strip():
                        continue
                    reference = f"{self.column_name(current_column)}{current_row + 1}"
                    references.append(reference)
                    number = self.get_cell_number(current_row, current_column)
                    if number is not None:
                        values.append(number)

        if not values:
            QMessageBox.warning(self, "Math", "The selected cells contain no numeric values.")
            return

        operation_name = operation.currentText()
        if operation_name == "Sum":
            expression = "+".join(references)
        elif operation_name == "Average":
            expression = f"({'+'.join(references)})/{len(references)}"
        elif operation_name == "Minimum":
            expression = f"min({','.join(references)})"
        elif operation_name == "Maximum":
            expression = f"max({','.join(references)})"
        elif operation_name == "Product":
            expression = "*".join(references)
        elif operation_name == "Difference":
            expression = "-".join(references)
        else:
            expression = "/".join(references)

        formula = f"🜦{expression}🜦"
        self.set_item_text(row, column, formula)

    def open_csv(self):
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Open Data", "", "RTDF Files (*.rtdf);; CSV Files (*.csv);; All Files (*)"
        )
        if not file_name:
            return
        if not self.confirm_discard_changes():
            return
        self.load_csv(file_name)

    def load_csv(self, file_name):
        try:
            with open(file_name, "r", newline="", encoding="utf-8-sig") as csv_file:
                rows = list(csv_module.reader(csv_file))
        except (OSError, csv_module.Error) as error:
            QMessageBox.critical(self, "Open CSV", f"Could not open the file:\n{error}")
            return

        self.applying_change = True
        try:
            self.table.clearContents()
            for row_index, row in enumerate(rows):
                if row_index >= self.table.rowCount():
                    self.table.setRowCount(row_index + 1)
                for column_index, value in enumerate(row):
                    if column_index >= self.table.columnCount():
                        self.table.setColumnCount(column_index + 1)
                        self.table.setHorizontalHeaderItem(
                            column_index, QTableWidgetItem(chr(ord("A") + column_index))
                        )
                    item = QTableWidgetItem(value)
                    self.table.setItem(row_index, column_index, item)
                    self.apply_markdown_format(item)
        finally:
            self.applying_change = False

        self.recompute_formula_cells()
        self.item_text = {
            (row, column): self.table.item(row, column).text()
            for row in range(self.table.rowCount())
            for column in range(self.table.columnCount())
            if self.table.item(row, column) is not None
        }
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.current_file = file_name
        self.update_history_actions()
        self.mark_saved()

    def save_csv(self):
        if self.current_file:
            return self.write_csv(self.current_file)
        return self.save_csv_as()

    def save_csv_as(self):
        file_name, selected_filter = QFileDialog.getSaveFileName(
            self, "Save Data", "", "RTDF Files (*.rtdf);; CSV Files (*.csv);;All Files (*)"
        )
        if not file_name:
            return False
        lower_name = file_name.lower()
        if "RTDF Files" in selected_filter or lower_name.endswith(".rtdf"):
            if not lower_name.endswith(".rtdf"):
                file_name += ".rtdf"
        elif not lower_name.endswith(".csv"):
            file_name += ".csv"
        return self.write_csv(file_name)

    def plain_csv_text(self, text):
        if self.extract_formula(text) is not None:
            return self.evaluate_formula(text)
        return text.translate(str.maketrans("", "", MARKDOWN_MARKERS.replace("🜦", "")))

    def write_csv(self, file_name):
        last_row = -1
        last_column = -1
        for row in range(self.table.rowCount()):
            for column in range(self.table.columnCount()):
                item = self.table.item(row, column)
                if item is not None and item.text():
                    last_row = max(last_row, row)
                    last_column = max(last_column, column)

        temp_name = None
        try:
            directory = os.path.dirname(os.path.abspath(file_name))
            with tempfile.NamedTemporaryFile(
                mode="w",
                newline="",
                encoding="utf-8-sig",
                dir=directory,
                delete=False,
            ) as csv_file:
                temp_name = csv_file.name
                writer = csv_module.writer(csv_file)
                is_rtdf = file_name.lower().endswith(".rtdf")
                for row in range(last_row + 1):
                    writer.writerow([
                        (
                            self.table.item(row, column).text()
                            if is_rtdf
                            else self.plain_csv_text(self.table.item(row, column).text())
                        )
                        if self.table.item(row, column) is not None
                        else ""
                        for column in range(last_column + 1)
                    ])
            os.replace(temp_name, file_name)
        except (OSError, csv_module.Error) as error:
            if temp_name:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
            QMessageBox.critical(self, "Save CSV", f"Could not save the file:\n{error}")
            return False

        self.current_file = file_name
        self.mark_saved()
        return True
