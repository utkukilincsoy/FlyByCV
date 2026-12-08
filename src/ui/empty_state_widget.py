"""Ortak boş durum bileşeni: ikon, başlık, bir-iki satır açıklama ve isteğe bağlı birincil düğme."""
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from src.ui.icons import get_icon

_ICON_SIZE = 40


class EmptyStateWidget(QFrame):
    """Metni `text()` ile okunur; görünürlüğü çağıran sekme (`setVisible`) yönetir."""

    def __init__(
        self,
        title: str,
        text: str,
        icon_key: str = "empty",
        action_text: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("class", "card")

        self._icon_label = QLabel(self)
        self._icon_label.setAlignment(Qt.AlignCenter)
        icon = get_icon(icon_key)
        if not icon.isNull():
            self._icon_label.setPixmap(icon.pixmap(_ICON_SIZE, _ICON_SIZE))

        self._title_label = QLabel(title, self)
        self._title_label.setAlignment(Qt.AlignCenter)
        self._title_label.setStyleSheet("font-size: 16px; font-weight: bold;")

        self._text_label = QLabel(text, self)
        self._text_label.setWordWrap(True)
        self._text_label.setAlignment(Qt.AlignCenter)
        self._text_label.setProperty("class", "secondary")

        self.action_button: Optional[QPushButton] = None

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.addWidget(self._icon_label)
        layout.addWidget(self._title_label)
        layout.addWidget(self._text_label)
        if action_text:
            self.action_button = QPushButton(action_text, self)
            self.action_button.setProperty("class", "primary")
            layout.addWidget(self.action_button, 0, Qt.AlignCenter)

    def text(self) -> str:
        return self._text_label.text()

    def title(self) -> str:
        return self._title_label.text()
