import os
import sys
import threading
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QPoint, Signal, QObject, QBuffer, QIODevice
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QPixmap, QIcon, QRadialGradient, QAction, QFont
from PySide6.QtWidgets import (QApplication, QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QPlainTextEdit, QLineEdit, QMenu, QSystemTrayIcon, QFileDialog, QMessageBox,
    QCheckBox, QComboBox, QFormLayout, QDialogButtonBox, QInputDialog)
from .core import Brain, Knowledge, DATA, load_settings, save_settings, read_file, save_answer, READ_EXT
from .voice import Voice
from .windows import capture_privacy, Hotkey, action_for, execute_action

COLORS = {'idle':'#43c9ff','listening':'#48eaa3','thinking':'#bd8cff','speaking':'#4be7ed','error':'#ff8585'}
STYLE = '''QWidget { background:#111b2a; color:#e3edf8; font-size:13px; }
QPushButton { background:#22354b; border:1px solid #35506a; padding:8px; border-radius:7px; }
QPushButton:hover { background:#2c4861; } QPushButton:disabled { color:#687689; }
QLineEdit,QPlainTextEdit,QComboBox { background:#0a1421; border:1px solid #35485e; padding:8px; border-radius:7px; selection-background-color:#245b87; }
QLabel { background:transparent; } QMenu { background:#172536; color:#e3edf8; padding:5px; } QMenu::item { padding:7px 18px; } QMenu::item:selected { background:#2a4c66; }'''


def draw_orb(p, size, state='idle', phase=0):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor(COLORS[state]); center = size/2
    glow = QRadialGradient(center, center, size/2)
    outer = QColor(color); outer.setAlpha(0)
    inner = QColor(color); inner.setAlpha(75)
    glow.setColorAt(0, inner); glow.setColorAt(.65, inner); glow.setColorAt(1, outer)
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(glow)); p.drawEllipse(0,0,size,size)
    p.setBrush(QColor('#0b1929')); p.setPen(QPen(color,1.2)); p.drawEllipse(8,8,size-16,size-16)
    p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(color,2.2))
    p.drawArc(12,12,size-24,size-24,int(phase*16),int(115*16))
    p.drawArc(12,12,size-24,size-24,int((phase+180)*16),int(115*16))
    p.setPen(QPen(color,2.4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
    for i,h in enumerate([6,12,19,12,6]):
        if state in ('listening','speaking'):
            h = max(5, h + ((phase//15+i*3)%8)-4)
        x=int(center-10+i*5); p.drawLine(x,int(center-h/2),x,int(center+h/2))


def icon():
    pix=QPixmap(64,64); pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix); draw_orb(p,64); p.end(); return QIcon(pix)


class Orb(QWidget):
    clicked=Signal(); double=Signal(); menu=Signal(QPoint)
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(64,64); self.state='idle'; self.phase=0; self.start=None; self.offset=None; self.drag=False; self.ignore_release=False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.click_timer=QTimer(self); self.click_timer.setSingleShot(True); self.click_timer.timeout.connect(self.clicked)
        self.animation=QTimer(self); self.animation.timeout.connect(self.tick); self.animation.start(55)
        self.setToolTip('JARVIS • click to listen • double click for text • right click for menu')
        a=QApplication.primaryScreen().availableGeometry(); self.move(a.right()-84,a.bottom()-92)
    def tick(self):
        self.phase=(self.phase+(3 if self.state=='idle' else 12))%360; self.update()
    def paintEvent(self,event):
        p=QPainter(self); draw_orb(p,64,self.state,self.phase); p.end()
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.start=e.globalPosition().toPoint(); self.offset=self.start-self.frameGeometry().topLeft(); self.drag=False; self.ignore_release=False
    def mouseMoveEvent(self,e):
        if self.start is not None and e.buttons() & Qt.MouseButton.LeftButton:
            pos=e.globalPosition().toPoint()
            if (pos-self.start).manhattanLength()>5: self.drag=True; self.click_timer.stop()
            if self.drag: self.move(pos-self.offset)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            if not self.drag and not self.ignore_release: self.click_timer.start(QApplication.doubleClickInterval())
            self.start=None; self.ignore_release=False
    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.click_timer.stop(); self.ignore_release=True; self.double.emit()
    def contextMenuEvent(self,e): self.menu.emit(e.globalPos())


class Bus(QObject):
    result=Signal(str); error=Signal(str); status=Signal(str); heard=Signal(str); wake=Signal(); wake_error=Signal(str); spoken=Signal(str); hotkey=Signal(); notice=Signal(str); indexed=Signal(str); attached=Signal(str,str)


class Panel(QDialog):
    def __init__(self, controller):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.c=controller; self.setWindowTitle('JARVIS • Assistant'); self.resize(520,560); self.setStyleSheet(STYLE)
        layout=QVBoxLayout(self); top=QHBoxLayout(); title=QLabel('J.A.R.V.I.S.'); title.setStyleSheet('font-size:19px;font-weight:bold;color:#65d7ff;'); top.addWidget(title); top.addStretch(); close=QPushButton('Collapse'); close.clicked.connect(self.hide); top.addWidget(close); layout.addLayout(top)
        self.status=QLabel('Ready'); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.chat=QPlainTextEdit(); self.chat.setReadOnly(True); self.chat.setPlaceholderText('Ask a question, write code, or attach a document.'); layout.addWidget(self.chat,1)
        self.attach_label=QLabel('No attachment'); self.attach_label.setWordWrap(True); layout.addWidget(self.attach_label)
        self.input=QPlainTextEdit(); self.input.setPlaceholderText('Type your request…'); self.input.setMaximumHeight(95); layout.addWidget(self.input)
        r=QHBoxLayout(); self.send=QPushButton('Send'); self.send.clicked.connect(self.send_text); r.addWidget(self.send); self.mic=QPushButton('Voice'); self.mic.clicked.connect(controller.listen); r.addWidget(self.mic); self.web=QCheckBox('Web research'); r.addWidget(self.web); layout.addLayout(r)
        r=QHBoxLayout()
        for label,fn in [('Attach file',controller.attach),('Screen',controller.screen),('Copy answer',controller.copy_answer),('Save as',controller.export)]:
            b=QPushButton(label); b.clicked.connect(fn); r.addWidget(b)
        layout.addLayout(r)
        r=QHBoxLayout()
        for label,fn in [('Add knowledge',controller.index_file),('Clear attachment',controller.clear_attachment),('New chat',controller.new_chat),('Settings',controller.preferences)]:
            b=QPushButton(label); b.clicked.connect(fn); r.addWidget(b)
        layout.addLayout(r)
        self.web.setToolTip('Uses optional OpenAI web search; can incur usage charges.')
    def send_text(self):
        text=self.input.toPlainText().strip()
        if text and self.c.ask(text): self.input.clear()
    def closeEvent(self,e): e.ignore(); self.hide()
    def add(self,who,text): self.chat.appendPlainText(f'{who}\n{text}\n')


class SettingsDialog(QDialog):
    def __init__(self, c):
        super().__init__(c.panel); self.setWindowTitle('JARVIS settings'); self.setStyleSheet(STYLE); self.setMinimumWidth(440); self.fields={}; layout=QVBoxLayout(self); form=QFormLayout(); layout.addLayout(form)
        s=c.settings
        for key,label,options in [('provider','AI provider',['ollama','openai']),('language','Speech language',['auto','en','te','hi'])]:
            w=QComboBox(); w.addItems(options); w.setCurrentText(s[key]); self.fields[key]=w; form.addRow(label,w)
        for key,label in [('model','Local text model'),('vision_model','Local vision model'),('cloud_model','OpenAI model'),('ollama_url','Ollama address'),('whisper_model','Whisper model')]:
            w=QLineEdit(str(s[key])); self.fields[key]=w; form.addRow(label,w)
        for key,label in [('speak','Speak replies aloud'),('wake_word','Listen for Hey JARVIS (optional)'),('capture_privacy','Request Windows capture exclusion'),('use_knowledge','Retrieve saved personal knowledge')]:
            w=QCheckBox(); w.setChecked(s[key]); self.fields[key]=w; form.addRow(label,w)
        note=QLabel('Cloud mode sends requests and selected context to OpenAI; API usage can cost money. Wake word uses the microphone continuously on-device. Capture exclusion is best-effort, not a security guarantee. Share a specific app window for privacy.'); note.setWordWrap(True); layout.addWidget(note)
        note2=QLabel('API key: set OPENAI_API_KEY in Windows before launch. No key is stored by this app.'); note2.setWordWrap(True); layout.addWidget(note2)
        clear=QPushButton('Clear saved knowledge'); clear.clicked.connect(c.clear_knowledge); layout.addWidget(clear)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def values(self):
        return {k:(w.isChecked() if isinstance(w,QCheckBox) else w.currentText() if isinstance(w,QComboBox) else w.text().strip()) for k,w in self.fields.items()}


class Controller(QObject):
    def __init__(self, app):
        super().__init__(); self.app=app; self.settings=load_settings(); self.brain=Brain(self.settings); self.knowledge=Knowledge(); self.voice=Voice(); self.bus=Bus(); self.busy=False; self.state='idle'; self.attachment=''; self.image=None; self.last=''; self.pending_file=''; self.closing=False
        self.orb=Orb(); self.panel=Panel(self); self.tray=QSystemTrayIcon(icon(),self); self.tray.setToolTip('JARVIS'); self.tray_menu=self.make_menu(); self.tray.setContextMenu(self.tray_menu); self.tray.activated.connect(self.tray_activated); self.tray.show()
        self.orb.clicked.connect(self.listen); self.orb.double.connect(self.show_panel); self.orb.menu.connect(self.popup_menu)
        for sig,slot in [(self.bus.result,self.on_result),(self.bus.error,self.on_error),(self.bus.status,self.set_state),(self.bus.heard,self.on_heard),(self.bus.wake,self.on_wake),(self.bus.wake_error,self.wake_failed),(self.bus.spoken,self.on_spoken),(self.bus.hotkey,self.toggle_orb),(self.bus.notice,self.notice),(self.bus.indexed,self.on_indexed),(self.bus.attached,self.on_attached)]: sig.connect(slot)
        self.hotkey=Hotkey(self.bus.hotkey.emit,self.bus.notice.emit); self.orb.show(); self.apply_privacy(); self.app.aboutToQuit.connect(self.shutdown); QTimer.singleShot(500,self.resume_wake)
    def make_menu(self):
        m=QMenu(); m.setStyleSheet(STYLE)
        for text,fn in [('Listen / stop listening',self.listen),('Open conversation',self.show_panel),('Show / hide icon',self.toggle_orb),('Analyze screen',self.screen),('Settings',self.preferences),('Quit JARVIS',self.app.quit)]: m.addAction(text,fn)
        return m
    def popup_menu(self,pos): self.make_menu().exec(pos)
    def tray_activated(self,reason):
        if reason==QSystemTrayIcon.ActivationReason.Trigger: self.show_panel()
    def show_panel(self):
        if not self.panel.isVisible():
            a=QApplication.primaryScreen().availableGeometry(); self.panel.move(max(a.left(),a.right()-self.panel.width()-25),max(a.top(),a.bottom()-self.panel.height()-90))
        self.panel.show(); self.apply_privacy(); self.panel.raise_(); self.panel.activateWindow(); self.panel.input.setFocus()
    def toggle_orb(self):
        if self.orb.isVisible(): self.orb.hide(); self.panel.hide()
        else: self.orb.show(); self.apply_privacy()
    def apply_privacy(self):
        enabled=self.settings['capture_privacy']
        results=[capture_privacy(int(w.winId()),enabled) for w in (self.orb,self.panel) if w.isVisible()]
        if enabled and any(not ok for ok,msg in results): self.notice(next(msg for ok,msg in results if not ok))
        elif enabled: self.panel.status.setText('Capture exclusion requested. Verify with your sharing app.')
    def notice(self,text):
        self.panel.status.setText(text)
        if not self.settings['capture_privacy']: self.tray.showMessage('JARVIS',text,QSystemTrayIcon.MessageIcon.Information,4500)
    def set_state(self,state):
        self.state=state; self.orb.state=state; self.orb.update(); self.panel.status.setText({'idle':'Ready','listening':'Listening — click again to stop (12 seconds max)','thinking':'Processing…','speaking':'Speaking…','error':'An error occurred'}[state]); self.panel.mic.setText('Stop' if state=='listening' else 'Voice')
    def begin(self,state):
        self.busy=True; self.panel.send.setEnabled(False); self.voice.pause_wake(); self.set_state(state)
    def finish(self):
        self.busy=False; self.panel.send.setEnabled(True); self.set_state('idle'); QTimer.singleShot(250,self.resume_wake)
    def worker(self,fn):
        def run():
            try: fn()
            except Exception as e: self.bus.error.emit(str(e))
        threading.Thread(target=run,daemon=True).start()
    def resume_wake(self):
        if not self.closing and not self.busy and self.settings['wake_word']:
            self.voice.start_wake(self.bus.wake.emit,self.bus.wake_error.emit)
            if self.voice.stop_wake.is_set(): QTimer.singleShot(500,self.resume_wake)
    def on_wake(self):
        if not self.busy and self.settings['wake_word']: self.listen()
    def wake_failed(self,msg):
        self.settings['wake_word']=False; save_settings(self.settings); self.notice('Wake word disabled: '+msg+' (click-to-talk remains available).')
    def listen(self):
        if self.state=='listening': self.voice.stop_record.set(); return
        if self.busy: return
        self.voice.stop_record.clear(); self.begin('listening'); settings=dict(self.settings)
        def run():
            self.voice.wait_wake_stopped(); audio=self.voice.record(); self.bus.status.emit('thinking'); text=self.voice.transcribe(audio,settings); self.bus.heard.emit(text)
        self.worker(run)
    def on_heard(self,text):
        self.busy=False
        if not text: self.finish(); self.notice('No speech detected. Try again.'); return
        self.ask(text,voice=True)
    def ask(self,text,voice=False):
        if self.busy: return False
        self.panel.add('You',text); action=action_for(text)
        if action:
            self.show_panel()
            if QMessageBox.question(self.panel,'Confirm action','Open the requested app, folder or browser?')!=QMessageBox.StandardButton.Yes:
                self.panel.add('JARVIS','Action cancelled.'); self.finish(); return True
        self.begin('thinking'); settings=dict(self.settings); attachment=self.attachment; image=self.image; web=self.panel.web.isChecked()
        def run():
            if action: answer=execute_action(action)
            else:
                context=attachment
                if settings['use_knowledge']: context+='\n'+self.knowledge.search(text)
                answer=self.brain.ask(text,context,image,web)
            self.bus.result.emit(answer)
        self.worker(run); return True
    def on_result(self,text):
        self.last=text; self.panel.add('JARVIS',text)
        if not self.panel.isVisible() and (not self.settings['speak'] or '```' in text): self.show_panel()
        if self.settings['speak']:
            self.set_state('speaking')
            def speak():
                err=''
                try: self.voice.speak(text)
                except Exception as e: err=str(e)
                self.bus.spoken.emit(err)
            self.worker(speak)
        else: self.finish()
    def on_spoken(self,err):
        self.finish()
        if err: self.show_panel(); self.notice('Voice output unavailable: '+err)
    def on_error(self,msg):
        self.finish(); self.show_panel(); self.panel.add('Error',msg); self.panel.status.setText('Request failed — see details below.')
    def attach(self):
        if self.busy: return
        path,_=QFileDialog.getOpenFileName(self.panel,'Select reference file','','Supported files ('+' '.join('*'+x for x in sorted(READ_EXT))+')')
        if not path: return
        self.begin('thinking')
        def run(): self.bus.attached.emit(Path(path).name,read_file(path))
        self.worker(run)
    def on_attached(self,name,text):
        self.attachment=f'File: {name}\n'+text; self.image=None; self.panel.attach_label.setText('Attached: '+name+' (first 24,000 characters per request)'); self.finish()
    def clear_attachment(self):
        if self.busy: return
        self.attachment=''; self.image=None; self.panel.attach_label.setText('No attachment')
    def screen(self):
        if self.busy: return
        self.show_panel()
        if QMessageBox.question(self.panel,'Screen analysis','Capture your primary screen once? The screenshot is sent to the configured AI provider when you submit a question. Close any sensitive content first.')!=QMessageBox.StandardButton.Yes: return
        self.panel.hide(); self.orb.hide(); self.begin('thinking')
        def snap():
            try:
                screen=QApplication.primaryScreen(); pix=screen.grabWindow(0)
                if pix.isNull(): raise RuntimeError('Screen capture was unavailable.')
                if pix.width()>1600: pix=pix.scaledToWidth(1600,Qt.TransformationMode.SmoothTransformation)
                buf=QBuffer(); buf.open(QIODevice.OpenModeFlag.WriteOnly); pix.save(buf,'PNG'); self.image=bytes(buf.data()); self.attachment=''; self.panel.attach_label.setText('Screen snapshot attached • clear when done')
                self.orb.show(); self.finish(); self.show_panel(); self.panel.input.setPlaceholderText('Ask about this screenshot…')
            except Exception as e: self.orb.show(); self.on_error(str(e))
        QTimer.singleShot(350,snap)
    def index_file(self):
        if self.busy: return
        path,_=QFileDialog.getOpenFileName(self.panel,'Add to local knowledge','','Supported files ('+' '.join('*'+x for x in sorted(READ_EXT))+')')
        if not path: return
        if QMessageBox.question(self.panel,'Save local knowledge','Store extracted text in the local SQLite database? It is not encrypted. Retrieved passages are sent to the configured AI provider only when knowledge retrieval is enabled.')!=QMessageBox.StandardButton.Yes: return
        self.begin('thinking')
        def run():
            n=self.knowledge.add(str(Path(path).resolve()),read_file(path)); self.bus.indexed.emit(f'Indexed {n} passages from {Path(path).name}. Enable knowledge retrieval in Settings.')
        self.worker(run)
    def on_indexed(self,text): self.finish(); self.panel.add('Knowledge',text)
    def clear_knowledge(self):
        if self.busy: return
        if QMessageBox.question(self.panel,'Clear knowledge','Delete all indexed passages from the active knowledge database?')==QMessageBox.StandardButton.Yes: self.knowledge.clear(); self.notice('Knowledge index cleared.')
    def copy_answer(self):
        if self.last: self.app.clipboard().setText(self.last); self.panel.status.setText('Last answer copied.')
    def export(self):
        if not self.last: return
        path,_=QFileDialog.getSaveFileName(self.panel,'Save last answer as',str(Path.home()/'Documents'/'jarvis-answer.txt'),'Text (*.txt);;Markdown (*.md);;Word (*.docx);;Python (*.py);;Java (*.java);;SQL (*.sql);;All files (*)')
        if path:
            try: save_answer(path,self.last); self.notice('Saved '+path)
            except Exception as e: self.on_error(str(e))
    def new_chat(self):
        if self.busy: return
        self.brain.history.clear(); self.panel.chat.clear(); self.last=''; self.clear_attachment()
    def preferences(self):
        if self.busy: self.notice('Finish the active request first.'); return
        self.voice.pause_wake(); self.show_panel(); d=SettingsDialog(self)
        if d.exec()==QDialog.DialogCode.Accepted:
            self.settings.update(d.values()); save_settings(self.settings); self.apply_privacy()
        QTimer.singleShot(400,self.resume_wake)
    def shutdown(self):
        self.closing=True; self.voice.pause_wake(); self.voice.stop_record.set(); self.hotkey.close(); self.tray.hide()


def main():
    app=QApplication(sys.argv); app.setQuitOnLastWindowClosed(False); app.setApplicationName('JARVIS'); app.setWindowIcon(icon())
    try: controller=Controller(app)
    except Exception as e:
        QMessageBox.critical(None,'JARVIS could not start',str(e)); return 1
    return app.exec()
