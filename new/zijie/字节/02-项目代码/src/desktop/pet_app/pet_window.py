"""
PetWindow - frameless, transparent, always-on-top window playing the pet GIF.
- Drag: hold left mouse button anywhere on the pet
- Single-click (no drag): opens QuickChatBubble
- Right-click: context menu with "Deep Chat" option
- Double-click: opens the web UI in the default browser
"""
import logging
import webbrowser
import os
from PySide6.QtCore import Qt, QPoint, QSize
from PySide6.QtGui import QMovie, QImageReader, QCursor
from PySide6.QtWidgets import QWidget, QLabel, QApplication, QMenu

from .presets import resolve_pet_image, resolve_pet_action_image

logger = logging.getLogger(__name__)

DEFAULT_PET_SIZE = QSize(200, 200)
DRAG_THRESHOLD_PX = 5


class PetWindow(QWidget):
    def __init__(self, base_url: str = 'http://localhost:5010'):
        super().__init__()
        self.base_url = base_url
        self._drag_offset: QPoint | None = None
        self._press_pos: QPoint | None = None
        self._is_dragging = False
        self._drag_visual_active = False
        self._current_pet_id: str | None = None
        self._current_status: str | None = None
        self._pet_data: dict | None = None

        self.setWindowTitle('PlantPet')
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(DEFAULT_PET_SIZE)

        self.label = QLabel(self)
        self.label.setGeometry(0, 0, DEFAULT_PET_SIZE.width(), DEFAULT_PET_SIZE.height())
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # 等比缩放：QMovie 自己按宽高比渲染，label 居中显示，留白透明
        self.label.setScaledContents(False)

        self._movie: QMovie | None = None

        # Place near bottom-right of primary screen initially
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 60, screen.bottom() - self.height() - 80)

        # Default placeholder before any state arrives
        self._load_default_gif()

        # Chat components (injected from main.py)
        self._quick_chat = None
        self._chat_dialog = None

    # ---- public API ----------------------------------------------------------

    def set_chat_components(self, quick_chat, chat_dialog):
        """Inject QuickChatBubble and ChatDialog from main.py."""
        self._quick_chat = quick_chat
        self._chat_dialog = chat_dialog

    def apply_state(self, pet_data: dict | None):
        """Switch GIF based on petData received from server."""
        self._pet_data = pet_data
        # 拖拽中 SSE 推新状态:只缓存数据,不切 GIF,避免覆盖 drag.gif。
        # 松手时 _reapply_current_state() 会用最新的 _pet_data 重新解析。
        if self._drag_visual_active:
            return
        if not pet_data:
            self._load_default_gif()
            return

        self._update_identity_text(pet_data)
        pet_id = pet_data.get('petId')
        fallback_pet_id = pet_data.get('fallbackPetId') or pet_id
        status = pet_data.get('lastStatus')
        asset_pack = pet_data.get('assetPack') if isinstance(pet_data.get('assetPack'), dict) else {}
        manifest_url = asset_pack.get('manifestUrl') or pet_data.get('manifestUrl')
        if pet_id != self._current_pet_id or status != self._current_status:
            image_path = resolve_pet_image(
                pet_id,
                status,
                manifest_url=manifest_url,
                fallback_pet_id=fallback_pet_id,
            )
            if image_path:
                self._set_movie(image_path)
                self._current_pet_id = pet_id
                self._current_status = status
                logger.info(f"[PetWindow] switched to {pet_id}/{status}: {image_path}")
            else:
                logger.warning(f"[PetWindow] no image resolved for pet={pet_id} status={status}")

        # Sync pet info to chat components
        self._sync_chat_info(pet_data)

    def speak(self, text: str, duration_ms: int = 3500):
        """Show a quick speech bubble near the pet (called by QuickChatBubble after reply)."""
        # QuickChatBubble already handles its own display;
        # this method exists for compatibility and future bubble overlay.
        return None

    # ---- internal ------------------------------------------------------------

    def _sync_chat_info(self, pet_data: dict):
        """Update chat components with current pet info."""
        pet_id = pet_data.get('petId') or pet_data.get('petUuid') or ''
        pet_name = pet_data.get('petName') or '植物精灵'
        plant_name = pet_data.get('plantName') or ''
        personality = pet_data.get('personality') or ''
        status = pet_data.get('lastStatus') or 'happy'

        if self._quick_chat:
            self._quick_chat.set_pet_info(pet_id, pet_name, plant_name, personality)
        if self._chat_dialog:
            self._chat_dialog.set_pet_info(pet_id, pet_name, plant_name, personality, status)

    def _load_default_gif(self):
        path = resolve_pet_image('greenie', 'happy', None)
        if path:
            self._set_movie(path)

    def _update_identity_text(self, pet_data: dict):
        profile = pet_data.get('plantProfile') if isinstance(pet_data.get('plantProfile'), dict) else {}
        pet_name = pet_data.get('petName') or 'PlantPet'
        plant_name = profile.get('plantName') or pet_data.get('plantName') or ''
        status = pet_data.get('lastStatus') or ''
        parts = [part for part in (pet_name, plant_name, status) if part]
        text = ' - '.join(parts) if parts else 'PlantPet'
        self.setWindowTitle(text)
        self.setToolTip(text)

    def _set_movie(self, file_path: str):
        if self._movie:
            self._movie.stop()
            self._movie.deleteLater()
        movie = QMovie(file_path)
        if not movie.isValid():
            logger.error(f"[PetWindow] invalid movie: {file_path}")
            return
        movie.setCacheMode(QMovie.CacheMode.CacheAll)
        # 用 QImageReader 提前读原始尺寸（仅头部，不触发完整解码），按宽高比 fit 进窗口
        src = QImageReader(file_path).size()
        if src.isValid() and src.width() > 0 and src.height() > 0:
            target = self._fit_in_box(src, self.size())
            movie.setScaledSize(target)
            logger.info(
                f"[PetWindow] {os.path.basename(file_path)}: "
                f"{src.width()}x{src.height()} -> {target.width()}x{target.height()}"
            )
        else:
            logger.warning(f"[PetWindow] could not read size for {file_path}; using native")
        self.label.setMovie(movie)
        movie.start()
        self._movie = movie

    def _enter_drag_visual(self):
        """Switch to the pet's drag GIF on first move past DRAG_THRESHOLD_PX.
        If no drag asset is defined for this pet, keep the current frame —
        do NOT fall back to greenie/succy drag.gif (would look wrong on custom pets)."""
        pet_data = self._pet_data or {}
        pet_id = pet_data.get('petId')
        fallback_pet_id = pet_data.get('fallbackPetId') or pet_id
        path = (
            resolve_pet_action_image(pet_id, 'drag')
            or resolve_pet_action_image(fallback_pet_id, 'drag')
        )
        if not path:
            return
        self._set_movie(path)
        self._drag_visual_active = True

    def _reapply_current_state(self):
        """Re-resolve the GIF from the latest _pet_data after a drag ends.
        Force a refresh by clearing the cached (pet_id, status) pair, so apply_state
        won't short-circuit when the underlying state hasn't changed."""
        self._current_pet_id = None
        self._current_status = None
        if self._pet_data:
            self.apply_state(self._pet_data)
        else:
            self._load_default_gif()

    @staticmethod
    def _fit_in_box(src: QSize, box: QSize) -> QSize:
        """Scale src to fit inside box while preserving aspect ratio."""
        scale = min(box.width() / src.width(), box.height() / src.height())
        return QSize(max(1, int(src.width() * scale)), max(1, int(src.height() * scale)))

    # ---- mouse handling ------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._drag_offset = self._press_pos - self.frameGeometry().topLeft()
            self._is_dragging = False
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        cur = event.globalPosition().toPoint()
        if not self._is_dragging and self._press_pos is not None:
            if (cur - self._press_pos).manhattanLength() > DRAG_THRESHOLD_PX:
                self._is_dragging = True
                # Hide quick chat when dragging starts
                if self._quick_chat and self._quick_chat.isVisible():
                    self._quick_chat.hide_event()
                self._enter_drag_visual()
        self.move(cur - self._drag_offset)
        event.accept()

    def mouseReleaseEvent(self, event):
        was_drag = self._is_dragging
        had_drag_visual = self._drag_visual_active
        self._drag_offset = None
        self._is_dragging = False
        if had_drag_visual:
            self._drag_visual_active = False
            self._reapply_current_state()
        if event.button() == Qt.MouseButton.LeftButton and not was_drag:
            # Single click (no drag) -> open quick chat bubble
            event.accept()
            self._on_single_click()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            logger.info(f"[PetWindow] double-click -> open {self.base_url}")
            webbrowser.open(self.base_url)

    def _on_single_click(self):
        """Handle single click: show quick chat bubble."""
        logger.info("[PetWindow] single-click -> open quick chat")
        if self._quick_chat:
            self._quick_chat.show_bubble()

    def _show_context_menu(self, global_pos):
        """Show right-click context menu."""
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: white; border: 1px solid #6b9e75; border-radius: 8px; padding: 6px; }"
            "QMenu::item { padding: 8px 24px; border-radius: 4px; }"
            "QMenu::item:selected { background: #e8f5e9; color: #2a3e2a; }"
        )

        action_chat = menu.addAction("💬 深入聊天")
        action_chat.triggered.connect(self._open_deep_chat)

        menu.addSeparator()

        action_show = menu.addAction("👀 显示/隐藏")
        action_show.triggered.connect(self._toggle_visible)

        action_web = menu.addAction("🌐 打开网页")
        action_web.triggered.connect(lambda: webbrowser.open(self.base_url))

        menu.addSeparator()

        action_quit = menu.addAction("❌ 退出")
        action_quit.triggered.connect(QApplication.instance().quit)

        menu.exec(global_pos)

    def _open_deep_chat(self):
        """Open the full chat dialog."""
        logger.info("[PetWindow] open deep chat dialog")
        if self._chat_dialog:
            self._chat_dialog.open_chat()
        else:
            logger.warning("[PetWindow] chat dialog not available")

    def _toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    # ---- visibility -----------------------------------------------------------

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._quick_chat and self._quick_chat.isVisible():
            self._quick_chat.hide_event()
