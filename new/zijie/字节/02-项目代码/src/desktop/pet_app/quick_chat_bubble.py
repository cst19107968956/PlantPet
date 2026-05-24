"""
QuickChatBubble - 单击桌宠时弹出的快捷对话气泡
- 在桌宠上方/旁边弹出
- 显示最近1-2条消息
- 有快速输入框，回车或点击发送
- 失焦后自动隐藏
"""
import logging
import requests

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QGraphicsOpacityEffect,
    QApplication, QScrollArea, QFrame,
)

logger = logging.getLogger(__name__)


class QuickChatBubble(QWidget):
    """快捷对话气泡——单击桌宠触发"""

    def __init__(self, pet_window, base_url: str = 'http://localhost:5010'):
        super().__init__(
            None,  # 顶级窗口，不跟随宠物z-order（避免被主窗口遮挡）
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self._pet = pet_window
        self.base_url = base_url.rstrip('/')
        self._pet_id: str | None = None
        self._pet_name: str = '植物精灵'
        self._personality: str = ''
        self._plant_name: str = ''

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedWidth(280)

        # 主布局
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(12, 12, 12, 12)
        self.main_layout.setSpacing(8)

        # 标题
        self.title_label = QLabel(self)
        self.title_label.setStyleSheet(
            "color: #4a7c59; font-size: 13px; font-weight: bold;"
        )
        self.main_layout.addWidget(self.title_label)

        # 消息区域（最近2条）
        self.messages_frame = QFrame(self)
        self.messages_frame.setStyleSheet(
            "QFrame { background: rgba(255,255,255,200); border-radius: 10px; }"
        )
        self.messages_layout = QVBoxLayout(self.messages_frame)
        self.messages_layout.setContentsMargins(8, 8, 8, 8)
        self.messages_layout.setSpacing(6)
        self.main_layout.addWidget(self.messages_frame)

        # 消息标签（动态创建）
        self.msg_labels: list[QLabel] = []

        # 输入区域
        input_layout = QHBoxLayout()
        input_layout.setSpacing(6)

        self.input_field = QLineEdit(self)
        self.input_field.setPlaceholderText("和植物说点什么...")
        self.input_field.setStyleSheet(
            "QLineEdit {"
            "  background: rgba(255,255,255,230);"
            "  border: 1px solid rgba(150,200,150,180);"
            "  border-radius: 16px;"
            "  padding: 6px 12px;"
            "  color: #2a3e2a;"
            "  font-size: 12px;"
            "}"
        )
        self.input_field.returnPressed.connect(self._on_send)
        input_layout.addWidget(self.input_field, 1)

        self.send_btn = QPushButton("发送", self)
        self.send_btn.setFixedSize(48, 32)
        self.send_btn.setStyleSheet(
            "QPushButton {"
            "  background: #6b9e75; color: white; border-radius: 16px;"
            "  font-size: 12px; font-weight: bold;"
            "}"
            "QPushButton:hover { background: #5a8a64; }"
            "QPushButton:pressed { background: #4a7a54; }"
            "QPushButton:disabled { background: #a0b8a5; }"
        )
        self.send_btn.clicked.connect(self._on_send)
        input_layout.addWidget(self.send_btn)

        self.main_layout.addLayout(input_layout)

        # 装饰：底部小三角（用CSS实现）
        self.setStyleSheet(
            "QuickChatBubble {"
            "  background: rgba(245,250,245,245);"
            "  border-radius: 16px;"
            "  border: 2px solid rgba(150,200,150,200);"
            "}"
        )

        # 自动隐藏定时器
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        # 淡入淡出
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(0.0)

        self._fade = QPropertyAnimation(self._opacity_effect, b'opacity', self)
        self._fade.setDuration(200)
        self._fade.setEasingCurve(QEasingCurve.Type.InOutQuad)

        # 加载状态
        self._is_loading = False

    # ---- public API ----------------------------------------------------------

    def set_pet_info(self, pet_id: str, pet_name: str, plant_name: str, personality: str):
        """更新宠物信息"""
        self._pet_id = pet_id
        self._pet_name = pet_name or '植物精灵'
        self._plant_name = plant_name or ''
        self._personality = personality or ''
        self.title_label.setText(f"🌿 {self._pet_name}")

    def show_bubble(self):
        """显示气泡（相对于桌宠定位）"""
        if not self._pet_id:
            logger.debug("[QuickChat] no pet_id, skip")
            return

        self._reposition()
        self._load_recent_messages()
        self.show()
        self.raise_()
        self._fade_in()

        # 重置自动隐藏
        self._hide_timer.stop()
        self._hide_timer.start(15000)  # 15秒后自动隐藏

        self.input_field.setFocus()

    def hide_event(self):
        """外部调用的安全隐藏"""
        self._fade_out()

    # ---- internal ------------------------------------------------------------

    def _reposition(self):
        """定位到桌宠上方"""
        if not self._pet:
            return
        pg = self._pet.geometry()
        screen = self._pet.screen().availableGeometry()

        # 默认在桌宠上方居中
        x = pg.x() + pg.width() // 2 - self.width() // 2
        y = pg.y() - self.height() - 10

        # 边界检查
        if y < screen.top() + 40:
            y = pg.y() + pg.height() + 10  # 下方
        if x < screen.left() + 10:
            x = screen.left() + 10
        if x + self.width() > screen.right() - 10:
            x = screen.right() - self.width() - 10

        self.move(x, y)

    def _fade_in(self):
        self._fade.stop()
        self._fade.setStartValue(self._opacity_effect.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()

    def _fade_out(self):
        self._fade.stop()
        self._fade.setStartValue(self._opacity_effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.hide)
        self._fade.start()

    def _load_recent_messages(self):
        """从后端加载最近的消息"""
        # 清空现有消息
        for lbl in self.msg_labels:
            lbl.deleteLater()
        self.msg_labels.clear()

        try:
            r = requests.get(
                f"{self.base_url}/api/pet/{self._pet_id}/history?limit=3",
                timeout=3
            )
            if r.status_code == 200:
                data = r.json()
                conversations = data.get('conversations', [])
                chat_entries = [c for c in conversations if c.get('type') == 'chat']

                if chat_entries:
                    # 显示最近2条
                    for entry in chat_entries[-2:]:
                        self._add_message_line(
                            entry.get('user_message', ''),
                            entry.get('ai_response', ''),
                            entry.get('timestamp', '')
                        )
                else:
                    self._add_welcome_line()
            else:
                self._add_welcome_line()
        except Exception as e:
            logger.warning(f"[QuickChat] 加载消息失败: {e}")
            self._add_welcome_line()

    def _add_message_line(self, user_msg: str, ai_resp: str, timestamp: str):
        """添加一条消息到显示区"""
        # 用户消息（右对齐，灰色小字）
        user_lbl = QLabel(f"主人: {user_msg[:30]}{'...' if len(user_msg) > 30 else ''}")
        user_lbl.setStyleSheet("color: #888; font-size: 11px;")
        user_lbl.setWordWrap(True)
        self.messages_layout.addWidget(user_lbl)
        self.msg_labels.append(user_lbl)

        # AI回复（左对齐，绿色）
        ai_lbl = QLabel(f"{self._pet_name}: {ai_resp[:40]}{'...' if len(ai_resp) > 40 else ''}")
        ai_lbl.setStyleSheet("color: #4a7c59; font-size: 12px; font-weight: 500;")
        ai_lbl.setWordWrap(True)
        self.messages_layout.addWidget(ai_lbl)
        self.msg_labels.append(ai_lbl)

    def _add_welcome_line(self):
        """显示欢迎语"""
        welcome = QLabel(f"{self._pet_name}在等主人说话呢~")
        welcome.setStyleSheet("color: #6b9e75; font-size: 12px; font-style: italic;")
        welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.messages_layout.addWidget(welcome)
        self.msg_labels.append(welcome)

    def _on_send(self):
        """发送消息"""
        text = self.input_field.text().strip()
        if not text or self._is_loading or not self._pet_id:
            return

        self._is_loading = True
        self.send_btn.setEnabled(False)
        self.send_btn.setText("...")

        # 先显示用户消息
        self._clear_messages()
        user_lbl = QLabel(f"主人: {text}")
        user_lbl.setStyleSheet("color: #888; font-size: 11px;")
        user_lbl.setWordWrap(True)
        self.messages_layout.addWidget(user_lbl)
        self.msg_labels.append(user_lbl)

        # 显示"正在输入"
        typing_lbl = QLabel(f"{self._pet_name}正在思考...")
        typing_lbl.setStyleSheet("color: #aaa; font-size: 12px; font-style: italic;")
        self.messages_layout.addWidget(typing_lbl)
        self.msg_labels.append(typing_lbl)

        # 调用后端API
        try:
            r = requests.post(
                f"{self.base_url}/api/pet/{self._pet_id}/chat",
                json={
                    "message": text,
                    "pet_name": self._pet_name,
                    "plant_name": self._plant_name,
                    "personality": self._personality,
                },
                timeout=15,
            )
            typing_lbl.deleteLater()
            self.msg_labels.remove(typing_lbl)

            if r.status_code == 200:
                data = r.json()
                reply = data.get('reply', '...')
                mood = data.get('mood', '')
                action = data.get('action', '')

                # 显示回复
                display_text = reply
                if action:
                    display_text = f"{reply} ({action})"

                ai_lbl = QLabel(f"{self._pet_name}: {display_text}")
                ai_lbl.setStyleSheet("color: #4a7c59; font-size: 12px; font-weight: 500;")
                ai_lbl.setWordWrap(True)
                self.messages_layout.addWidget(ai_lbl)
                self.msg_labels.append(ai_lbl)

                # 如果桌宠有 speak 方法，也显示气泡
                if hasattr(self._pet, 'speak'):
                    self._pet.speak(reply, duration_ms=4000)

                # 更新个性信息（后端可能返回推断的性格）
                if data.get('personality') and not self._personality:
                    self._personality = data['personality']

                self.input_field.clear()
                # 重置自动隐藏计时器
                self._hide_timer.stop()
                self._hide_timer.start(15000)
            else:
                err_lbl = QLabel("网络好像不太稳定...再试一次？")
                err_lbl.setStyleSheet("color: #c44; font-size: 12px;")
                self.messages_layout.addWidget(err_lbl)
                self.msg_labels.append(err_lbl)
        except Exception as e:
            logger.error(f"[QuickChat] 发送失败: {e}")
            if typing_lbl in self.msg_labels:
                typing_lbl.deleteLater()
                self.msg_labels.remove(typing_lbl)
            err_lbl = QLabel("连接失败...请检查网络")
            err_lbl.setStyleSheet("color: #c44; font-size: 12px;")
            self.messages_layout.addWidget(err_lbl)
            self.msg_labels.append(err_lbl)
        finally:
            self._is_loading = False
            self.send_btn.setEnabled(True)
            self.send_btn.setText("发送")

    def _clear_messages(self):
        """清空消息显示区"""
        for lbl in self.msg_labels:
            lbl.deleteLater()
        self.msg_labels.clear()

    # ---- event overrides -----------------------------------------------------

    def focusOutEvent(self, event):
        """失焦后延迟隐藏"""
        super().focusOutEvent(event)
        self._hide_timer.stop()
        self._hide_timer.start(5000)  # 失焦5秒后隐藏

    def enterEvent(self, event):
        """鼠标进入时取消自动隐藏"""
        super().enterEvent(event)
        self._hide_timer.stop()

    def leaveEvent(self, event):
        """鼠标离开时恢复自动隐藏"""
        super().leaveEvent(event)
        self._hide_timer.stop()
        self._hide_timer.start(8000)
