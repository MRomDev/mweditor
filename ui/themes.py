# -*- coding: utf-8 -*-

DARK_THEME = """
QMainWindow, QDialog {
    background-color: #18181b;
    color: #f4f4f5;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 10pt;
}

QWidget {
    color: #f4f4f5;
}

QMenuBar {
    background-color: #18181b;
    border-bottom: 1px solid #27272a;
}

QMenuBar::item {
    background-color: transparent;
    padding: 6px 12px;
}

QMenuBar::item:selected {
    background-color: #27272a;
    border-radius: 4px;
}

QMenu {
    background-color: #18181b;
    border: 1px solid #27272a;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 20px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #27272a;
    color: #ffffff;
}

QMenu::separator {
    height: 1px;
    background-color: #27272a;
    margin: 4px 0px;
}

QPushButton {
    background-color: #27272a;
    border: 1px solid #3f3f46;
    border-radius: 6px;
    color: #f4f4f5;
    padding: 6px 16px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #3f3f46;
    border-color: #52525b;
}

QPushButton:pressed {
    background-color: #18181b;
}

QPushButton:disabled {
    background-color: #18181b;
    border-color: #27272a;
    color: #71717a;
}

QLineEdit, QDoubleSpinBox, QComboBox {
    background-color: #202024;
    border: 1px solid #3f3f46;
    border-radius: 6px;
    color: #f4f4f5;
    padding: 5px 10px;
}

QLineEdit:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #3b82f6;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 20px;
    border-left-width: 0px;
}

QScrollBar:vertical {
    background-color: #18181b;
    width: 12px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background-color: #3f3f46;
    min-height: 20px;
    border-radius: 6px;
    margin: 2px;
}

QScrollBar::handle:vertical:hover {
    background-color: #52525b;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: #18181b;
    height: 12px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background-color: #3f3f46;
    min-width: 20px;
    border-radius: 6px;
    margin: 2px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #52525b;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QTabWidget::pane {
    border: 1px solid #27272a;
    background-color: #18181b;
}

QTabBar::tab {
    background-color: #202024;
    border: 1px solid #27272a;
    border-bottom-color: transparent;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 16px;
    color: #a1a1aa;
}

QTabBar::tab:selected {
    background-color: #18181b;
    color: #f4f4f5;
    border-bottom-color: #18181b;
}

QListWidget, QTableWidget, QTreeView, QListView {
    background-color: #1c1c1f;
    alternate-background-color: #242427;
    border: 1px solid #27272a;
    border-radius: 6px;
    gridline-color: #27272a;
}

QListWidget::item, QTableWidget::item, QTreeView::item, QListView::item {
    padding: 6px;
    border-radius: 4px;
}

QListWidget::item:hover, QTableWidget::item:hover, QTreeView::item:hover, QListView::item:hover {
    background-color: #27272a;
}

QListWidget::item:selected, QTableWidget::item:selected, QTreeView::item:selected, QListView::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

QTreeView::branch {
    background-color: #1c1c1f;
}

QTreeView::branch:selected {
    background-color: #2563eb;
}

QTreeView::branch:hover {
    background-color: #27272a;
}

QToolButton {
    background-color: #27272a;
    border: 1px solid #3f3f46;
    border-radius: 4px;
    padding: 4px;
}

QToolButton:hover {
    background-color: #3f3f46;
}

QToolButton:pressed {
    background-color: #18181b;
}

QHeaderView::section {
    background-color: #27272a;
    color: #f4f4f5;
    padding: 6px;
    border: 1px solid #1c1c1f;
}

QGroupBox {
    border: 1px solid #27272a;
    border-radius: 6px;
    margin-top: 12px;
    font-weight: bold;
    padding-top: 8px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
}

QCheckBox {
    spacing: 8px;
}

#RuleBlockFrame {
    background-color: #202024;
    border: 1px solid #27272a;
    border-radius: 6px;
}

QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #18181b;
    border: none;
}

QProgressBar {
    background-color: #27272a;
    border: 1px solid #3f3f46;
    border-radius: 6px;
    text-align: center;
    color: #f4f4f5;
    font-weight: bold;
}

QProgressBar::chunk {
    border-radius: 4px;
}
"""

LIGHT_THEME = """
QMainWindow, QDialog {
    background-color: #f4f4f5;
    color: #18181b;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 10pt;
}

QWidget {
    color: #18181b;
}

QMenuBar {
    background-color: #f4f4f5;
    border-bottom: 1px solid #e4e4e7;
}

QMenuBar::item {
    background-color: transparent;
    padding: 6px 12px;
}

QMenuBar::item:selected {
    background-color: #e4e4e7;
    border-radius: 4px;
}

QMenu {
    background-color: #ffffff;
    border: 1px solid #e4e4e7;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 20px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #e4e4e7;
    color: #000000;
}

QMenu::separator {
    height: 1px;
    background-color: #e4e4e7;
    margin: 4px 0px;
}

QPushButton {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    color: #18181b;
    padding: 6px 16px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #f4f4f5;
    border-color: #a1a1aa;
}

QPushButton:pressed {
    background-color: #e4e4e7;
}

QPushButton:disabled {
    background-color: #f4f4f5;
    border-color: #e4e4e7;
    color: #a1a1aa;
}

QLineEdit, QDoubleSpinBox, QComboBox {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    color: #18181b;
    padding: 5px 10px;
}

QLineEdit:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #3b82f6;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 20px;
    border-left-width: 0px;
}

QScrollBar:vertical {
    background-color: #f4f4f5;
    width: 12px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background-color: #d4d4d8;
    min-height: 20px;
    border-radius: 6px;
    margin: 2px;
}

QScrollBar::handle:vertical:hover {
    background-color: #a1a1aa;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: #f4f4f5;
    height: 12px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background-color: #d4d4d8;
    min-width: 20px;
    border-radius: 6px;
    margin: 2px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #a1a1aa;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QTabWidget::pane {
    border: 1px solid #e4e4e7;
    background-color: #ffffff;
}

QTabBar::tab {
    background-color: #f4f4f5;
    border: 1px solid #e4e4e7;
    border-bottom-color: transparent;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 16px;
    color: #71717a;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #18181b;
    border-bottom-color: #ffffff;
}

QListWidget, QTableWidget, QTreeView, QListView {
    background-color: #ffffff;
    alternate-background-color: #f4f4f5;
    border: 1px solid #e4e4e7;
    border-radius: 6px;
    gridline-color: #e4e4e7;
}

QListWidget::item, QTableWidget::item, QTreeView::item, QListView::item {
    padding: 6px;
    border-radius: 4px;
}

QListWidget::item:hover, QTableWidget::item:hover, QTreeView::item:hover, QListView::item:hover {
    background-color: #f4f4f5;
}

QListWidget::item:selected, QTableWidget::item:selected, QTreeView::item:selected, QListView::item:selected {
    background-color: #3b82f6;
    color: #ffffff;
}

QTreeView::branch {
    background-color: #ffffff;
}

QTreeView::branch:selected {
    background-color: #3b82f6;
}

QTreeView::branch:hover {
    background-color: #f4f4f5;
}

QToolButton {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 4px;
    padding: 4px;
}

QToolButton:hover {
    background-color: #f4f4f5;
}

QToolButton:pressed {
    background-color: #e4e4e7;
}

QHeaderView::section {
    background-color: #e4e4e7;
    color: #18181b;
    padding: 6px;
    border: 1px solid #ffffff;
}

QGroupBox {
    border: 1px solid #e4e4e7;
    border-radius: 6px;
    margin-top: 12px;
    font-weight: bold;
    padding-top: 8px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
}

QCheckBox {
    spacing: 8px;
}

#RuleBlockFrame {
    background-color: #f8f9fa;
    border: 1px solid #dee2e6;
    border-radius: 6px;
}

QScrollArea, QScrollArea > QWidget > QWidget {
    background-color: #f4f4f5;
    border: none;
}

QProgressBar {
    background-color: #e4e4e7;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    text-align: center;
    color: #18181b;
    font-weight: bold;
}

QProgressBar::chunk {
    border-radius: 4px;
}
"""
