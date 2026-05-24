"""
PetTray - system tray icon + context menu.
- Left click: toggle pet window visibility
- Right click: menu (chat / pause / show / open settings / quit)
"""
import logging
import webbrowser
from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QIcon, QAction, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication

from .presets import resolve_pet_image

logger = logging.getLogger(__name__)


class PetTray(QObject):
    def __init__(self, base_url: str, pet_window, chat_dialog=None, parent=None):
        super().__init__(parent)
        self.base_url = base_url
        self.pet_window = pet_window
        self.chat_dialog = chat_dialog

        icon = self._build_icon()
        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip('PlantPet')

        menu = QMenu()

        action_chat = QAction('💬 深入聊天', menu)
        action_chat.triggered.connect(self._open_chat)
        menu.addAction(action_chat)

        menu.addSeparator()

        action_pause = QAction('暂停', menu)
        action_pause.triggered.connect(self._pause_pet)
        menu.addAction(action_pause)

        action_show = QAction('显示', menu)
        action_show.triggered.connect(self._show_pet)
        menu.addAction(action_show)

        action_open = QAction('打开设置', menu)
        action_open.triggered.connect(self._open_browser)
        menu.addAction(action_open)

        action_quit = QAction('退出', menu)
        action_quit.triggered.connect(QApplication.instance().quit)
        menu.addAction(action_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_activated)

    def _build_icon(self) -> QIcon:
        path = resolve_pet_image('greenie', 'happy', None)
        if path:
            pix = QPixmap(path)
            if not pix.isNull():
                pix = pix.scaled(
                    32, 32,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                return QIcon(pix)
        return QIcon()

    def show(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            logger.warning('[Tray] system tray not available on this platform')
            return
        self.tray.show()

    def hide(self):
        self.tray.hide()

    def _toggle_pet(self):
        if self.pet_window.isVisible():
            self._pause_pet()
        else:
            self._show_pet()

    def _pause_pet(self):
        self.pet_window.hide()

    def _show_pet(self):
        self.pet_window.show()
        self.pet_window.raise_()

    def _open_browser(self):
        webbrowser.open(self.base_url)

    def _open_chat(self):
        if self.chat_dialog:
            self.chat_dialog.open_chat()
        else:
            logger.warning('[Tray] chat dialog not available')

    def _on_activated(self, reason):
        # Single left click on tray toggles
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_pet()
