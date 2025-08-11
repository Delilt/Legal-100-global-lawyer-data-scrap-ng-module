import sys
import pandas as pd
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                           QPushButton, QTableWidget, QTableWidgetItem, QLabel,
                           QTextEdit, QLineEdit, QMessageBox, QProgressBar,
                           QHBoxLayout, QCheckBox)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Konfigürasyon
CHROMEDRIVER_PATH = "C:/Users/dteme/anaconda3/Lib/site-packages/seleniumbase/drivers/chromedriver.exe"
LAWYER_URL = "https://www.legal500.com/firms/50571-latham-watkins-llp/c-china/lawyers"
CSV_FILE = "kişi-mail.csv"

class ScrapingThread(QThread):
    """Arka planda scraping işlemini yürüten thread"""
    progress_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, list)
    
    def run(self):
        driver = webdriver.Chrome(service=Service(CHROMEDRIVER_PATH))
        wait = WebDriverWait(driver, 20)
        
        try:
            self.progress_signal.emit("Sayfa yükleniyor...")
            driver.get(LAWYER_URL)
            
            self.progress_signal.emit("Firma bilgisi alınıyor...")
            firma = wait.until(
                EC.visibility_of_element_located(
                    (By.XPATH, "/html/body/div[3]/main/header/div/div/div/h1")
                )
            ).text
            
            self.progress_signal.emit("Avukat listesi bulunuyor...")
            lawyer_section = wait.until(
                EC.presence_of_element_located(
                    (By.XPATH, "/html/body/div[3]/main/div/div/div[2]/div[3]/section/div/div")
                )
            )
            
            lawyer_articles = lawyer_section.find_elements(By.TAG_NAME, "article")
            lawyer_data = []
            total = len(lawyer_articles)
            
            for idx, art in enumerate(lawyer_articles, 1):
                try:
                    self.progress_signal.emit(f"Avukat bilgileri alınıyor... ({idx}/{total})")
                    
                    link_elem = art.find_element(By.TAG_NAME, "a")
                    lawyer_url = link_elem.get_attribute("href")
                    
                    driver.get(lawyer_url)
                    wait.until(
                        EC.visibility_of_element_located(
                            (By.XPATH, "/html/body/div[3]/main/div/div/div[2]/div[2]")
                        )
                    )
                    
                    name = driver.find_element(
                        By.XPATH,
                        "/html/body/div[3]/main/div/div/div[2]/div[2]/div/header/div/h2"
                    ).text
                    
                    try:
                        email_elem = driver.find_element(
                            By.XPATH,
                            "/html/body/div[3]/main/div/div/div[2]/div[2]/div/section[1]/ul/li[2]/span[2]/a"
                        )
                        email = email_elem.get_attribute("href").replace("mailto:", "")
                    except:
                        email = ""
                        
                    try:
                        position = driver.find_element(
                            By.XPATH,
                            "/html/body/div[3]/main/div/div/div[2]/div[2]/div/div[1]/section[2]/div/p"
                        ).text
                    except:
                        position = ""
                    
                    lawyer_data.append({
                        "Avukat Adı": name,
                        "E-posta": email,
                        "Pozisyon": position
                    })
                    
                except Exception as e:
                    self.progress_signal.emit(f"Hata: {str(e)}")
                    continue
            
            # Verileri CSV'ye kaydet
            df = pd.DataFrame(lawyer_data)
            df.to_csv(CSV_FILE, index=False)
            self.finished_signal.emit(True, lawyer_data)
            
        except Exception as e:
            self.progress_signal.emit(f"Genel hata: {str(e)}")
            self.finished_signal.emit(False, [])
        finally:
            driver.quit()

class EmailThread(QThread):
    """Arka planda email gönderen thread"""
    progress_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool)
    
    def __init__(self, emails, subject, body):
        super().__init__()
        self.emails = emails
        self.subject = subject
        self.body = body
    
    def run(self):
        smtp_server = "smtp.gmail.com"
        smtp_port = 465
        sender_email = "dtemel844@gmail.com"
        sender_password = "vpex uxdi thny wnqn"
        
        try:
            self.progress_signal.emit("SMTP sunucusuna bağlanılıyor...")
            server = smtplib.SMTP_SSL(smtp_server, smtp_port)
            server.login(sender_email, sender_password)
            
            total = len(self.emails)
            for idx, email in enumerate(self.emails, 1):
                self.progress_signal.emit(f"Mail gönderiliyor... ({idx}/{total})")
                
                msg = MIMEMultipart()
                msg['From'] = sender_email
                msg['To'] = email
                msg['Subject'] = self.subject
                msg.attach(MIMEText(self.body, 'plain'))
                
                server.sendmail(sender_email, email, msg.as_string())
            
            server.quit()
            self.finished_signal.emit(True)
            
        except Exception as e:
            self.progress_signal.emit(f"Mail gönderme hatası: {str(e)}")
            self.finished_signal.emit(False)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Avukat Veri Toplama ve Mail Gönderme")
        self.setGeometry(100, 100, 800, 600)
        
        # Ana widget ve layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        
        # Scraping butonu
        self.scrape_btn = QPushButton("Veri Toplamayı Başlat")
        self.scrape_btn.clicked.connect(self.start_scraping)
        layout.addWidget(self.scrape_btn)
        
        # İlerleme çubuğu
        self.progress_label = QLabel("Hazır")
        layout.addWidget(self.progress_label)
        
        # Tablo
        self.table = QTableWidget()
        self.table.setColumnCount(4)  # Checkbox + 3 veri kolonu
        self.table.setHorizontalHeaderLabels(["Seç", "Avukat Adı", "E-posta", "Pozisyon"])
        layout.addWidget(self.table)
        
        # Mail gönderme formu
        mail_form = QWidget()
        mail_layout = QVBoxLayout(mail_form)
        
        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText("Mail Konusu")
        mail_layout.addWidget(self.subject_input)
        
        self.body_input = QTextEdit()
        self.body_input.setPlaceholderText("Mail İçeriği")
        mail_layout.addWidget(self.body_input)
        
        self.send_btn = QPushButton("Seçili Kişilere Mail Gönder")
        self.send_btn.clicked.connect(self.send_emails)
        mail_layout.addWidget(self.send_btn)
        
        layout.addWidget(mail_form)
        
        # Thread'ler
        self.scraping_thread = None
        self.email_thread = None
    
    def start_scraping(self):
        """Scraping işlemini başlat"""
        self.scrape_btn.setEnabled(False)
        self.progress_label.setText("Başlatılıyor...")
        
        self.scraping_thread = ScrapingThread()
        self.scraping_thread.progress_signal.connect(self.update_progress)
        self.scraping_thread.finished_signal.connect(self.scraping_finished)
        self.scraping_thread.start()
    
    def update_progress(self, message):
        """İlerleme mesajını güncelle"""
        self.progress_label.setText(message)
    
    def scraping_finished(self, success, data):
        """Scraping tamamlandığında çağrılır"""
        self.scrape_btn.setEnabled(True)
        
        if success:
            self.progress_label.setText("Veri toplama tamamlandı!")
            self.update_table(data)
        else:
            self.progress_label.setText("Veri toplama başarısız oldu!")
            QMessageBox.critical(self, "Hata", "Veri toplama işlemi başarısız oldu!")
    
    def update_table(self, data):
        """Tabloyu güncelle"""
        self.table.setRowCount(len(data))
        
        for row, lawyer in enumerate(data):
            # Checkbox
            checkbox = QWidget()
            checkbox_layout = QHBoxLayout(checkbox)
            checkbox_layout.setAlignment(Qt.AlignCenter)
            checkbox_layout.setContentsMargins(0, 0, 0, 0)
            
            cb = QCheckBox()
            checkbox_layout.addWidget(cb)
            self.table.setCellWidget(row, 0, checkbox)
            
            # Veri kolonları
            self.table.setItem(row, 1, QTableWidgetItem(lawyer["Avukat Adı"]))
            self.table.setItem(row, 2, QTableWidgetItem(lawyer["E-posta"]))
            self.table.setItem(row, 3, QTableWidgetItem(lawyer["Pozisyon"]))
        
        self.table.resizeColumnsToContents()
    
    def send_emails(self):
        """Seçili kişilere mail gönder"""
        selected_emails = []
        
        for row in range(self.table.rowCount()):
            checkbox_widget = self.table.cellWidget(row, 0)
            if checkbox_widget and checkbox_widget.findChild(QCheckBox).isChecked():
                email = self.table.item(row, 2).text()
                if email:  # Boş email adresi olmadığından emin ol
                    selected_emails.append(email)
        
        if not selected_emails:
            QMessageBox.warning(self, "Uyarı", "Lütfen en az bir kişi seçin!")
            return
        
        subject = self.subject_input.text()
        body = self.body_input.toPlainText()
        
        if not subject or not body:
            QMessageBox.warning(self, "Uyarı", "Lütfen konu ve içerik alanlarını doldurun!")
            return
        
        self.send_btn.setEnabled(False)
        self.progress_label.setText("Mailler gönderiliyor...")
        
        self.email_thread = EmailThread(selected_emails, subject, body)
        self.email_thread.progress_signal.connect(self.update_progress)
        self.email_thread.finished_signal.connect(self.email_finished)
        self.email_thread.start()
    
    def email_finished(self, success):
        """Mail gönderme işlemi tamamlandığında çağrılır"""
        self.send_btn.setEnabled(True)
        
        if success:
            self.progress_label.setText("Mailler başarıyla gönderildi!")
            QMessageBox.information(self, "Başarılı", "Tüm mailler gönderildi!")
        else:
            self.progress_label.setText("Mail gönderme başarısız oldu!")
            QMessageBox.critical(self, "Hata", "Mail gönderme işlemi başarısız oldu!")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_()) 