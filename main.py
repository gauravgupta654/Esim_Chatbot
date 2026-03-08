import sys
from PyQt5.QtWidgets import QApplication
from ui.chatbot_window import ChatbotWindow

def main():
    app = QApplication(sys.argv)
    
    # Set application style
    app.setStyle("Fusion")
    
    window = ChatbotWindow()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
