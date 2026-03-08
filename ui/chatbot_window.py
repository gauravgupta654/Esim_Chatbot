import os
import re
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextBrowser, QLineEdit,
    QPushButton, QLabel, QFileDialog, QMessageBox, QSpacerItem, QSizePolicy, QFrame, QGraphicsDropShadowEffect
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve, QTimer
from PyQt5.QtGui import QFont, QIcon, QColor, QCursor
from core.netlist_analyzer import NetlistAnalyzer
from core.logic import ChatbotLogic

class WorkerThread(QThread):
    response_ready = pyqtSignal(str)

    def __init__(self, bot_logic, user_input, facts):
        super().__init__()
        self.bot_logic = bot_logic
        self.user_input = user_input
        self.facts = facts

    def run(self):
        resp = self.bot_logic.handle_input(self.user_input, self.facts)
        # Adding an artificial small delay to mimic "thinking" of an AI
        self.msleep(600)
        self.response_ready.emit(resp)


class ChatbotWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("✨ eSim AI Copilot")
        self.resize(800, 950)
        
        # Configure the beautiful dark theme
        self.setStyleSheet("""
            QWidget {
                background-color: #0f172a;
                color: #f8fafc;
                font-family: 'Segoe UI', system-ui, sans-serif;
            }
            QLabel#TitleLabel {
                font-size: 26px;
                font-weight: bold;
                color: #38bdf8;
                letter-spacing: 1px;
            }
            QLabel#SubtitleLabel {
                font-size: 13px;
                color: #94a3b8;
                font-style: italic;
            }
            QTextBrowser {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 12px;
                padding: 15px;
                font-size: 15px;
                line-height: 1.6;
            }
            QLineEdit {
                background-color: #1e293b;
                border: 2px solid #334155;
                border-radius: 20px;
                padding: 12px 20px;
                color: #f1f5f9;
                font-size: 15px;
            }
            QLineEdit:focus {
                border: 2px solid #38bdf8;
                background-color: #0f172a;
            }
            QPushButton {
                background-color: #38bdf8;
                color: #0f172a;
                border: none;
                border-radius: 20px;
                padding: 10px 24px;
                font-weight: 800;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #7dd3fc;
            }
            QPushButton:pressed {
                background-color: #0ea5e9;
            }
            QPushButton:disabled {
                background-color: #334155;
                color: #64748b;
            }
            QPushButton#ActionBtn {
                background-color: #8b5cf6;
            }
            QPushButton#ActionBtn:hover {
                background-color: #a78bfa;
            }
            QPushButton#DestructBtn {
                background-color: transparent;
                border: 1px solid #ef4444;
                color: #ef4444;
            }
            QPushButton#DestructBtn:hover {
                background-color: #ef4444;
                color: #ffffff;
            }
        """)
        
        self.bot_logic = ChatbotLogic()
        self.current_netlist_path = None
        self.current_netlist_facts = ""
        self.worker = None

        self._init_ui()
        self._show_welcome_message()

    def _init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(15)

        # Header Section
        header_layout = QVBoxLayout()
        header_layout.setSpacing(5)
        
        title_lbl = QLabel("✨ eSim AI Copilot")
        title_lbl.setObjectName("TitleLabel")
        title_lbl.setAlignment(Qt.AlignCenter)
        
        self.netlist_lbl = QLabel("Ready • No Netlist Loaded")
        self.netlist_lbl.setObjectName("SubtitleLabel")
        self.netlist_lbl.setAlignment(Qt.AlignCenter)
        
        header_layout.addWidget(title_lbl)
        header_layout.addWidget(self.netlist_lbl)
        main_layout.addLayout(header_layout)

        # Chat display area
        self.chat_display = QTextBrowser()
        self.chat_display.setOpenExternalLinks(True)
        # Drop shadow for chat area
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 80))
        shadow.setOffset(0, 4)
        self.chat_display.setGraphicsEffect(shadow)
        main_layout.addWidget(self.chat_display, stretch=1)

        # Input Section
        input_layout = QHBoxLayout()
        input_layout.setSpacing(10)
        
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Ask me about SPICE, errors, or electronics...")
        self.input_field.returnPressed.connect(self.send_message)
        
        self.send_btn = QPushButton("🚀 Send")
        self.send_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.send_btn.clicked.connect(self.send_message)
        
        input_layout.addWidget(self.input_field, stretch=1)
        input_layout.addWidget(self.send_btn)
        
        # Action Buttons Layout
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(15)
        
        self.upload_netlist_btn = QPushButton("📁 Load Netlist")
        self.upload_netlist_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.upload_netlist_btn.clicked.connect(self.load_netlist)
        
        self.analyze_netlist_btn = QPushButton("🔍 Analyze Circuit")
        self.analyze_netlist_btn.setObjectName("ActionBtn")
        self.analyze_netlist_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.analyze_netlist_btn.clicked.connect(self.analyze_netlist)
        self.analyze_netlist_btn.setEnabled(False)
        
        self.clear_btn = QPushButton("🗑 Clear")
        self.clear_btn.setObjectName("DestructBtn")
        self.clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.clear_btn.clicked.connect(self.clear_chat)
        self.clear_btn.setMinimumWidth(100)
        
        btn_layout.addWidget(self.upload_netlist_btn)
        btn_layout.addWidget(self.analyze_netlist_btn)
        btn_layout.addItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
        btn_layout.addWidget(self.clear_btn)
        
        main_layout.addLayout(input_layout)
        main_layout.addLayout(btn_layout)
        
        self.setLayout(main_layout)

    def _markdown_to_html(self, text: str) -> str:
        # Simple markdown renderer for bold, italics, code
        text = text.replace('\n', '<br>').replace('\\n', '<br>')
        text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text) # Bold
        text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text) # Italics
        text = re.sub(r'```(.*?)```', r'<div style="background-color:#0f172a; padding:10px; border-radius:5px; font-family:monospace; margin:5px 0;">\1</div>', text, flags=re.DOTALL) # Code block
        text = re.sub(r'`(.*?)`', r'<span style="background-color:#0f172a; padding:2px 4px; border-radius:3px; font-family:monospace; color:#38bdf8;">\1</span>', text) # Inline code
        return text

    def append_message(self, sender: str, msg: str):
        is_user = (sender == "You")
        
        # Chat bubble styling
        if is_user:
            align = "right"
            bg_color = "#38bdf8"
            text_color = "#0f172a"
            margin = "margin-left: 20%; margin-right: 5px;"
            border_radius = "border-radius: 18px; border-bottom-right-radius: 4px;"
            sender_html = ""
        else:
            align = "left"
            bg_color = "#334155"
            text_color = "#f8fafc"
            margin = "margin-right: 20%; margin-left: 5px;"
            border_radius = "border-radius: 18px; border-bottom-left-radius: 4px;"
            sender_html = f'<div style="color: #94a3b8; font-size: 11px; margin-bottom: 4px; font-weight: bold; margin-left: 10px;">🤖 {sender}</div>'
        
        formatted_msg = self._markdown_to_html(msg)
        
        html_block = f'''
        <table width="100%" style="margin-bottom: 15px; border:none;">
            <tr>
                <td align="{align}" style="border:none;">
                    {sender_html}
                    <div style="background-color: {bg_color}; color: {text_color}; padding: 12px 18px; {border_radius}; {margin}; display: inline-block; font-size: 15px; box-shadow: 0 2px 5px rgba(0,0,0,0.2);">
                        {formatted_msg}
                    </div>
                </td>
            </tr>
        </table>
        '''
        
        self.chat_display.append(html_block)
        
        # Scroll to bottom smoothly
        v_bar = self.chat_display.verticalScrollBar()
        QTimer.singleShot(50, lambda: v_bar.setValue(v_bar.maximum()))

    def _show_welcome_message(self):
        # Trigger the bot to say hello nicely
        self.worker = WorkerThread(self.bot_logic, "hello", "")
        self.worker.response_ready.connect(self.on_bot_response)
        self.worker.start()
        
        # Auto-load the dummy circuit quietly
        sample_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_circuit.cir")
        if os.path.exists(sample_path):
            self.current_netlist_path = sample_path
            self.netlist_lbl.setText(f"Active Netlist: <b>sample_circuit.cir</b>")
            self.netlist_lbl.setStyleSheet("color: #34d399;") 
            self.analyze_netlist_btn.setEnabled(True)
            QTimer.singleShot(2500, self._auto_analyze)

    def _auto_analyze(self):
        self.append_message("System", "Automatically loaded `sample_circuit.cir`. Starting background syntactic analysis...")
        try:
            with open(self.current_netlist_path, 'r', encoding='utf-8') as f:
                content = f.read()
            facts = NetlistAnalyzer.extract_facts(content)
            self.current_netlist_facts = facts
            
            # Send the facts to the bot
            self.worker = WorkerThread(self.bot_logic, "netlist", self.current_netlist_facts)
            self.worker.response_ready.connect(self.on_bot_response)
            self.worker.start()
        except Exception as e:
            pass

    def load_netlist(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Netlist", "", "SPICE Netlist (*.cir *.cir.out);;All Files (*)"
        )
        if path:
            self.current_netlist_path = path
            filename = os.path.basename(path)
            self.netlist_lbl.setText(f"Active Netlist: <b>{filename}</b>")
            self.netlist_lbl.setStyleSheet("color: #34d399;") # change to green to indicate success
            self.analyze_netlist_btn.setEnabled(True)
            self.append_message("System", f"Loaded `{filename}` successfully. Click **Analyze Circuit** to parse it for errors or missing components.")

    def analyze_netlist(self):
        if not self.current_netlist_path: return
        try:
            with open(self.current_netlist_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self.append_message("System", "Running syntactic analysis, mapping nodes, and checking for floating points...")
            
            # Extract structured facts from the netlist analyzer (PR-434 logic)
            facts = NetlistAnalyzer.extract_facts(content)
            self.current_netlist_facts = facts
            
            # Have the bot immediately respond with the results of the exact facts
            self.worker = WorkerThread(self.bot_logic, "netlist", self.current_netlist_facts)
            self.worker.response_ready.connect(self.on_bot_response)
            self.worker.start()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to analyze: {e}")

    def send_message(self):
        text = self.input_field.text().strip()
        if not text: return
        
        self.input_field.clear()
        self.append_message("You", text)
        self.send_btn.setEnabled(False)
        self.input_field.setEnabled(False)

        self.worker = WorkerThread(self.bot_logic, text, self.current_netlist_facts)
        self.worker.response_ready.connect(self.on_bot_response)
        self.worker.start()

    def on_bot_response(self, response: str):
        self.append_message("eSim Copilot", response)
        self.send_btn.setEnabled(True)
        self.input_field.setEnabled(True)
        self.input_field.setFocus()

    def clear_chat(self):
        self.chat_display.clear()
        self.bot_logic.clear_history()
        self._show_welcome_message()
