from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..services import money


class Eur(int):
    pass


class Percent(int):
    pass


def horizontal(*items):
    layout = QHBoxLayout()
    for item in items:
        if isinstance(item, str):
            item = QLabel(item)
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


def button(text, action):
    b = QPushButton(text)
    b.clicked.connect(lambda: action())
    return b


class Cell(QTableWidgetItem):
    def __lt__(self, other):
        return self.key < other.key


class Table(QTableWidget):
    def __init__(self, headers):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(34)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setMinimumSectionSize(96)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        self.setMinimumHeight(130)

    def fill(self, rows):
        self.setSortingEnabled(False)
        self.clearContents()
        self.setRowCount(len(rows))
        for i, (obj, values) in enumerate(rows):
            for j, v in enumerate(values):
                text = str(v) if v is not None else "—"
                if isinstance(v, Eur):
                    text = money(v) + " €"
                if isinstance(v, date):
                    text = v.strftime("%d/%m/%Y")
                cell = Cell("" if isinstance(v, Percent) else text)
                cell.key = (
                    v
                    if isinstance(v, int)
                    else (v or date.max)
                    if isinstance(v, date) or v is None
                    else text.casefold()
                )
                cell.obj = obj
                cell.setToolTip(text)
                if isinstance(v, int):
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.setItem(i, j, cell)
                if isinstance(v, Percent):
                    bar = QProgressBar()
                    bar.setValue(int(v))
                    bar.setFormat("%p%")
                    self.setCellWidget(i, j, bar)
        self.resizeColumnsToContents()
        for j in range(self.columnCount()):
            self.setColumnWidth(j, min(310, self.columnWidth(j) + 15))
        self.setSortingEnabled(True)


def cards(labels, values):
    row = QHBoxLayout()
    for label, v in zip(labels, values):
        panel = QWidget()
        panel.setObjectName("card")
        col = QVBoxLayout(panel)
        col.addWidget(QLabel(label))
        amount = QLabel(money(v) + " €" if v is not None else "—")
        amount.setObjectName("amount")
        amount.setToolTip(amount.text())
        col.addWidget(amount)
        row.addWidget(panel, 1)
    return row


STYLE = """
QMainWindow, QScrollArea, QWidget#page {background:#f3f6fa;color:#192f45}
QWidget#page QLabel {color:#223951}
QListWidget {background:#18344c;color:#e3edf6;border:0;padding:12px 6px;font-size:14px}
QListWidget::item {padding:12px;border-radius:5px}
QListWidget::item:selected {background:#126e70;color:white}
QLabel#heading {font-size:24px;font-weight:600}
QLabel#section {font-size:16px;font-weight:600}
QWidget#card {background:white;border:1px solid #dce5ec;border-radius:8px}
QLabel#amount {font-size:18px;font-weight:bold;color:#086660}
QTableWidget {background:white;alternate-background-color:#eff5f9;color:#142f46;border:1px solid #dae3ec;selection-background-color:#136969;selection-color:white}
QHeaderView::section {padding:7px;background:#dfe9f1;color:#203b50;border:0;font-weight:bold}
QPushButton {background:white;color:#1b4056;border:1px solid #bdceda;border-radius:5px;padding:6px 12px}
QPushButton:hover {background:#e2eef5}
QPushButton:default,QPushButton#primary {background:#086961;color:white;border-color:#086961}
QProgressBar {border:1px solid #d2e0eb;background:#edf3f7;text-align:center;color:#142e42;border-radius:4px;margin:5px}
QProgressBar::chunk {background:#70d4bf}
QToolBar {spacing:8px;padding:5px}
"""
