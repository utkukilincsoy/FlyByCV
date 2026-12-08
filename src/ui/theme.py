"""qt-material tema uygulayıcı: koyu (varsayılan) / açık. Ağa çıkmaz, yalnızca stil sayfası uygular.

Pencerelerdeki özel stiller (sarı uyarı satırı, kırmızı ACİL DURDUR, test modu şeridi, güncelleme
şeridi) kendi arka plan + yazı rengini birlikte verdiği için iki temada da okunur kalır.
"""
import logging
from typing import Optional

from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)

THEME_LIGHT = "light"
THEME_DARK = "dark"
THEMES = (THEME_LIGHT, THEME_DARK)
THEME_LABELS_TR = {THEME_LIGHT: "Açık", THEME_DARK: "Koyu"}

DEFAULT_THEME = THEME_DARK  # ayar hiç kaydedilmemişse (veya bozuksa) kullanılan tema

_QT_MATERIAL_THEME = {THEME_LIGHT: "light_blue.xml", THEME_DARK: "dark_blue.xml"}

#: Renk ve ölçü sabitleri (qt-material'in üstüne binen QSS katmanı bunları kullanır).
TOKENS = {
    THEME_LIGHT: {
        "primary": "#2563EB",
        "primary_hover": "#1D4ED8",
        "danger": "#B91C1C",
        "danger_hover": "#991B1B",
        "on_filled": "#FFFFFF",
        "text_secondary": "#6B7280",
        "card_bg": "#FFFFFF",
        "card_border": "#E5E7EB",
        "disabled_bg": "#E5E7EB",
        "disabled_text": "#9CA3AF",
    },
    THEME_DARK: {
        "primary": "#3B82F6",
        "primary_hover": "#60A5FA",
        "danger": "#B91C1C",
        "danger_hover": "#DC2626",
        "on_filled": "#FFFFFF",
        "text_secondary": "#9CA3AF",
        "card_bg": "#2B3138",
        "card_border": "#3F4650",
        "disabled_bg": "#3A414A",
        "disabled_text": "#6B7280",
    },
}
SPACING = 8  # px; boşluklar 8'in katları
BODY_FONT_PX = 13
CARD_RADIUS = 6
CARD_PADDING = 12

_QSS_TEMPLATE = """
QWidget {{ font-size: {font}px; }}
QPushButton, QToolButton, QTabBar::tab, QHeaderView::section, QGroupBox {{ text-transform: none; }}
QPushButton {{ margin: 0px; padding: 0px {sp2}px; }}
QPushButton[class="primary"] {{
  background-color: {primary}; color: {on_filled}; border: 1px solid {primary};
}}
QPushButton[class="primary"]:hover {{ background-color: {primary_hover}; border-color: {primary_hover}; }}
QPushButton[class="primary"]:disabled {{
  background-color: {disabled_bg}; color: {disabled_text}; border-color: {disabled_bg};
}}
QPushButton[class="danger"] {{
  background-color: {danger}; color: {on_filled}; border: 1px solid {danger};
}}
QPushButton[class="danger"]:hover {{ background-color: {danger_hover}; border-color: {danger_hover}; }}
QPushButton[class="danger"]:disabled {{
  background-color: {disabled_bg}; color: {disabled_text}; border-color: {disabled_bg};
}}
QPushButton[class="flat"] {{ border: none; background: transparent; color: {primary}; }}
QFrame[class="card"] {{
  background-color: {card_bg}; border: 1px solid {card_border};
  border-radius: {radius}px; padding: {pad}px;
}}
QFrame[class="card"] QLabel {{ border: none; background: transparent; padding: 0px; }}
QLabel[class="secondary"] {{ color: {text_secondary}; }}
QLabel[class="pill"] {{
  border-radius: 10px; padding: 2px {sp}px; font-weight: bold;
}}
"""


def build_qss(theme: str) -> str:
    """qt-material'in üstüne eklenen ek stil katmanı (metin dönüşümü, primary/danger, kart)."""
    tokens = TOKENS[normalize_theme(theme)]
    return _QSS_TEMPLATE.format(
        font=BODY_FONT_PX, sp=SPACING, sp2=SPACING * 2, radius=CARD_RADIUS, pad=CARD_PADDING, **tokens
    )


def normalize_theme(name: object) -> str:
    return name if name in THEMES else DEFAULT_THEME


def apply_theme(app: Optional[QApplication], name: object) -> str:
    """Temayı uygular ve gerçekte uygulanan adı döndürür. qt-material yoksa/başarısızsa sessizce
    varsayılan Qt görünümünde kalır (uygulama açılmalı)."""
    theme = normalize_theme(name)
    from src.ui.icons import set_icon_theme

    set_icon_theme(theme)
    if app is None:
        return theme
    try:
        from qt_material import apply_stylesheet

        apply_stylesheet(
            app,
            theme=_QT_MATERIAL_THEME[theme],
            invert_secondary=(theme == THEME_LIGHT),
            extra={"density_scale": "-1"},
        )
        app.setStyleSheet(app.styleSheet() + build_qss(theme))
    except Exception:
        logger.warning("Tema uygulanamadı; varsayılan görünümle devam.", exc_info=True)
    return theme
