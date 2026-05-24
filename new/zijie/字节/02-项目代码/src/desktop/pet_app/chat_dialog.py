"""
ChatDialog - 独立对话窗口
右键"深入聊天"时打开的完整对话面板
- 消息历史列表（从后端加载）
- 输入框 + 发送
- 打字机效果
- 植物头像和状态显示
"""
import logging
import requests
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QSize
from PySide6.QtGui import QFont, QPixmap, QColor
from PySide6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QScrollArea, QFrame,
    QApplication, QSizePolicy, QTextEdit,
)

logger = logging.getLogger(__name__)


class _TypewriterThread(QThread):
    """后台线程：逐字显示打字机效果"""
    char_emitted = Signal(str)
    finished_sig = Signal()

    def __init__(self, text: str, delay_ms: int = 35):
        super().__init__()
        self.text = text
        self.delay_ms = delay_ms
        self._stop = False

    def run(self):
        for ch in self.text:
            if self._stop:
                break
            self.char_emitted.emit(ch)
            self.msleep(self.delay_ms)
        self.finished_sig.emit()

    def stop(self):
        self._stop = True


class ChatMessage(QFrame):
    """单条消息气泡组件"""

    def __init__(self, text: str, is_user: bool, sender_name: str = "", parent=None):
        super().__init__(parent)
        self.is_user = is_user
        self.full_text = text
        self._displayed_text = ""

        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("background: transparent;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        # 气泡标签
        self.bubble = QLabel(self)
        self.bubble.setWordWrap(True)
        self.bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.bubble.setMaximumWidth(360)
        self.bubble.setMinimumWidth(40)

        font = QFont()
        font.setPointSize(11)
        self.bubble.setFont(font)

        if is_user:
            # 用户消息：右侧，蓝色
            self.bubble.setStyleSheet(
                "QLabel {"
                "  background: #6b9e75; color: white;"
                "  border-radius: 16px; border-bottom-right-radius: 4px;"
                "  padding: 10px 14px;"
                "}"
            )
            layout.addStretch(1)
            layout.addWidget(self.bubble)
        else:
            # 植物消息：左侧，白色带绿边
            self.bubble.setStyleSheet(
                "QLabel {"
                "  background: white; color: #2a3e2a;"
                "  border-radius: 16px; border-bottom-left-radius: 4px;"
                "  padding: 10px 14px;"
                "  border: 1px solid rgba(150,200,150,150);"
                "}"
            )
            layout.addWidget(self.bubble)
            layout.addStretch(1)

        self.set_text(text)

    def set_text(self, text: str):
        self._displayed_text = text
        self.bubble.setText(text)
        self.bubble.adjustSize()
        self.adjustSize()

    def append_text(self, ch: str):
        self._displayed_text += ch
        self.bubble.setText(self._displayed_text)
        self.bubble.adjustSize()
        self.adjustSize()


class ChatDialog(QWidget):
    """独立对话窗口"""

    def __init__(self, base_url: str = 'http://localhost:5010', parent=None):
        super().__init__(parent)
        self.base_url = base_url.rstrip('/')
        self._pet_id: str | None = None
        self._pet_name: str = '植物精灵'
        self._plant_name: str = ''
        self._personality: str = ''
        self._status: str = 'happy'
        self._is_loading = False
        self._typewriter: _TypewriterThread | None = None

        self.setWindowTitle("与植物伙伴聊天")
        self.setMinimumSize(420, 540)
        self.resize(460, 600)
        self.setStyleSheet(
            "ChatDialog { background: #f5faf5; }"
        )

        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ===== 顶部栏 =====
        header = QFrame(self)
        header.setFixedHeight(60)
        header.setStyleSheet(
            "QFrame { background: #6b9e75; }"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 8, 16, 8)

        # 植物头像（用文字emoji代替）
        self.avatar_label = QLabel("🌿", header)
        self.avatar_label.setStyleSheet("font-size: 28px;")
        header_layout.addWidget(self.avatar_label)

        # 名字和状态
        name_layout = QVBoxLayout()
        name_layout.setSpacing(2)

        self.name_label = QLabel("植物精灵", header)
        self.name_label.setStyleSheet(
            "color: white; font-size: 15px; font-weight: bold;"
        )
        name_layout.addWidget(self.name_label)

        self.status_label = QLabel("状态: 健康开心", header)
        self.status_label.setStyleSheet(
            "color: rgba(255,255,255,0.85); font-size: 11px;"
        )
        name_layout.addWidget(self.status_label)

        header_layout.addLayout(name_layout)
        header_layout.addStretch(1)

        # 关闭按钮
        close_btn = QPushButton("✕", header)
        close_btn.setFixedSize(32, 32)
        close_btn.setStyleSheet(
            "QPushButton {"
            "  background: transparent; color: white;"
            "  font-size: 16px; font-weight: bold;"
            "  border-radius: 16px;"
            "}"
            "QPushButton:hover { background: rgba(255,255,255,0.2); }"
        )
        close_btn.clicked.connect(self.hide)
        header_layout.addWidget(close_btn)

        main_layout.addWidget(header)

        # ===== 消息滚动区域 =====
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            "QScrollArea { background: #f5faf5; border: none; }"
            "QScrollBar:vertical { width: 6px; background: transparent; }"
            "QScrollBar::handle:vertical { background: rgba(107,158,117,0.4); border-radius: 3px; }"
        )

        self.messages_container = QWidget()
        self.messages_layout = QVBoxLayout(self.messages_container)
        self.messages_layout.setContentsMargins(12, 12, 12, 12)
        self.messages_layout.setSpacing(8)
        self.messages_layout.addStretch(1)

        self.scroll.setWidget(self.messages_container)
        main_layout.addWidget(self.scroll, 1)

        # ===== 底部输入区 =====
        footer = QFrame(self)
        footer.setFixedHeight(64)
        footer.setStyleSheet(
            "QFrame { background: white; border-top: 1px solid rgba(150,200,150,120); }"
        )
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(12, 8, 12, 8)
        footer_layout.setSpacing(8)

        self.input_field = QLineEdit(footer)
        self.input_field.setPlaceholderText("想对植物伙伴说什么...")
        self.input_field.setStyleSheet(
            "QLineEdit {"
            "  background: #f0f7f0;"
            "  border: 1px solid rgba(150,200,150,150);"
            "  border-radius: 20px;"
            "  padding: 8px 16px;"
            "  color: #2a3e2a;"
            "  font-size: 13px;"
            "}"
        )
        self.input_field.returnPressed.connect(self._on_send)
        footer_layout.addWidget(self.input_field, 1)

        self.send_btn = QPushButton("发送", footer)
        self.send_btn.setFixedSize(60, 40)
        self.send_btn.setStyleSheet(
            "QPushButton {"
            "  background: #6b9e75; color: white;"
            "  border-radius: 20px;"
            "  font-size: 13px; font-weight: bold;"
            "}"
            "QPushButton:hover { background: #5a8a64; }"
            "QPushButton:pressed { background: #4a7a54; }"
            "QPushButton:disabled { background: #a0b8a5; }"
        )
        self.send_btn.clicked.connect(self._on_send)
        footer_layout.addWidget(self.send_btn)

        main_layout.addWidget(footer)

        # 消息列表缓存
        self._message_widgets: list[ChatMessage] = []

    # ---- public API ----------------------------------------------------------

    def set_pet_info(self, pet_id: str, pet_name: str, plant_name: str,
                     personality: str = '', status: str = 'happy'):
        """设置宠物信息"""
        self._pet_id = pet_id
        self._pet_name = pet_name or '植物精灵'
        self._plant_name = plant_name or ''
        self._personality = personality or ''
        self._status = status or 'happy'

        self.name_label.setText(self._pet_name)
        self._update_status_text()
        self.setWindowTitle(f"与 {self._pet_name} 聊天")

    def open_chat(self):
        """打开窗口并加载历史"""
        if not self._pet_id:
            logger.warning("[ChatDialog] no pet_id")
            return

        self.show()
        self.raise_()
        self._load_history()
        self.input_field.setFocus()

    def apply_state(self, pet_data: dict | None):
        """接收来自SSE的状态更新"""
        if not pet_data:
            return
        new_status = pet_data.get('lastStatus')
        if new_status and new_status != self._status:
            self._status = new_status
            self._update_status_text()

    # ---- internal ------------------------------------------------------------

    def _update_status_text(self):
        status_map = {
            'happy':   '健康开心 😊',
            'thirsty': '口渴缺水 💧',
            'sick':    '不舒服 🤒',
            'sleep':   '困倦 😴',
            'dying':   '状态危急 🚑',
        }
        text = status_map.get(self._status, f'状态: {self._status}')
        if self._personality:
            text += f"  ·  {self._personality}型"
        self.status_label.setText(text)

    def _load_history(self):
        """从后端加载历史消息"""
        self._clear_messages()

        try:
            r = requests.get(
                f"{self.base_url}/api/pet/{self._pet_id}/history?limit=50",
                timeout=5
            )
            if r.status_code != 200:
                return

            data = r.json()
            conversations = data.get('conversations', [])

            for entry in conversations:
                if entry.get('type') == 'chat':
                    user_msg = entry.get('user_message', '')
                    ai_resp = entry.get('ai_response', '')
                    if user_msg:
                        self._add_message(user_msg, is_user=True)
                    if ai_resp:
                        self._add_message(ai_resp, is_user=False, animate=False)
                elif entry.get('type') == 'diagnosis':
                    # 诊断记录显示为系统消息
                    persona = entry.get('persona', {})
                    mono = persona.get('monologue', '')
                    if mono:
                        self._add_system_message(f"📷 诊断时 {self._pet_name}说: {mono[:60]}...")

            # 滚动到底部
            QTimer.singleShot(100, self._scroll_to_bottom)

        except Exception as e:
            logger.warning(f"[ChatDialog] 加载历史失败: {e}")

    def _add_message(self, text: str, is_user: bool, animate: bool = True):
        """添加一条消息到列表"""
        sender = "主人" if is_user else self._pet_name
        msg_widget = ChatMessage(text, is_user, sender)
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, msg_widget)
        self._message_widgets.append(msg_widget)

        if not is_user and animate:
            # 打字机效果
            msg_widget.bubble.setText("")
            self._start_typewriter(msg_widget, text)
        else:
            msg_widget.set_text(text)

        self._scroll_to_bottom()
        return msg_widget

    def _add_system_message(self, text: str):
        """添加系统消息（居中，灰色小字）"""
        lbl = QLabel(text)
        lbl.setStyleSheet(
            "color: #999; font-size: 11px; padding: 4px;"
        )
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, lbl)

    def _start_typewriter(self, msg_widget: ChatMessage, text: str):
        """启动打字机效果"""
        if self._typewriter and self._typewriter.isRunning():
            self._typewriter.stop()
            self._typewriter.wait(500)

        self._typewriter = _TypewriterThread(text, delay_ms=30)

        def on_char(ch: str):
            msg_widget.append_text(ch)
            self._scroll_to_bottom()

        self._typewriter.char_emitted.connect(on_char)
        self._typewriter.finished_sig.connect(self._on_typewriter_finished)
        self._typewriter.start()

    def _on_typewriter_finished(self):
        self._typewriter = None

    def _scroll_to_bottom(self):
        """滚动到底部"""
        vsb = self.scroll.verticalScrollBar()
        vsb.setValue(vsb.maximum())

    def _clear_messages(self):
        """清空所有消息"""
        if self._typewriter and self._typewriter.isRunning():
            self._typewriter.stop()
            self._typewriter.wait(500)

        while self._message_widgets:
            w = self._message_widgets.pop()
            w.deleteLater()

        # 清除系统消息
        for i in range(self.messages_layout.count() - 1, -1, -1):
            item = self.messages_layout.itemAt(i)
            if item and item.widget() and not isinstance(item.widget(), ChatMessage):
                if item.widget() != self.messages_container:
                    item.widget().deleteLater()

    def _on_send(self):
        """发送消息"""
        text = self.input_field.text().strip()
        if not text or self._is_loading or not self._pet_id:
            return

        self._is_loading = True
        self.send_btn.setEnabled(False)
        self.send_btn.setText("发送中")

        # 显示用户消息
        self._add_message(text, is_user=True, animate=False)
        self.input_field.clear()

        # 调用后端
        try:
            r = requests.post(
                f"{self.base_url}/api/pet/{self._pet_id}/chat",
                json={
                    "message": text,
                    "pet_name": self._pet_name,
                    "plant_name": self._plant_name,
                    "personality": self._personality,
                },
                timeout=20,
            )

            if r.status_code == 200:
                data = r.json()
                reply = data.get('reply', '...')
                mood = data.get('mood', '')
                action = data.get('action', '')

                # 更新状态
                if data.get('personality') and not self._personality:
                    self._personality = data['personality']

                # 显示回复（带动画）
                display = reply
                if action:
                    display = f"{reply}\n（{action}）"
                self._add_message(display, is_user=False, animate=True)
            else:
                self._add_system_message("⚠️ 网络不稳定，植物伙伴没听清...")
        except Exception as e:
            logger.error(f"[ChatDialog] 发送失败: {e}")
            self._add_system_message("⚠️ 连接失败，请检查网络后重试")
        finally:
            self._is_loading = False
            self.send_btn.setEnabled(True)
            self.send_btn.setText("发送")
            self.input_field.setFocus()

    def closeEvent(self, event):
        """关闭时只隐藏，不销毁"""
        if self._typewriter and self._typewriter.isRunning():
            self._typewriter.stop()
            self._typewriter.wait(500)
        event.ignore()
        self.hide()
