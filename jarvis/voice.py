import threading
import time

class Voice:
    def __init__(self):
        self.model = None
        self.model_name = None
        self.stop_record = threading.Event()
        self.stop_wake = threading.Event()
        self.wake_thread = None

    def record(self, seconds=12):
        import numpy as np
        import sounddevice as sd
        chunks = []
        def callback(indata, frames, timing, status):
            chunks.append(indata.copy())
        with sd.InputStream(samplerate=16000, channels=1, dtype='float32', blocksize=1280, callback=callback):
            deadline = time.monotonic() + seconds
            while not self.stop_record.is_set() and time.monotonic() < deadline:
                time.sleep(.05)
        if not chunks:
            return np.array([], dtype=np.float32)
        return np.concatenate(chunks).reshape(-1)

    def transcribe(self, audio, settings):
        from faster_whisper import WhisperModel
        if len(audio) < 3200:
            return ''
        name = settings['whisper_model']
        if self.model is None or self.model_name != name:
            self.model = WhisperModel(name, device='cpu', compute_type='int8')
            self.model_name = name
        lang = settings.get('language', 'auto')
        segments, _ = self.model.transcribe(audio, language=None if lang=='auto' else lang, vad_filter=True, beam_size=3)
        return ' '.join(s.text.strip() for s in segments).strip()

    def speak(self, text):
        import pyttsx3
        import re
        clean = re.sub(r'```[\s\S]*?```', ' Code is available in the conversation panel. ', text)
        engine = pyttsx3.init()
        try:
            engine.setProperty('rate', 175)
            engine.say(clean[:3500])
            engine.runAndWait()
        finally:
            engine.stop()

    def start_wake(self, detected, failed):
        if self.wake_thread and self.wake_thread.is_alive():
            return
        self.stop_wake.clear()
        def loop():
            hit = False
            try:
                import sounddevice as sd
                from openwakeword.model import Model
                model = Model(wakeword_models=['hey jarvis'], inference_framework='onnx')
                if self.stop_wake.is_set():
                    return
                with sd.InputStream(samplerate=16000, channels=1, dtype='int16', blocksize=1280) as stream:
                    while not self.stop_wake.is_set():
                        audio, _ = stream.read(1280)
                        scores = model.predict(audio.reshape(-1))
                        if max(scores.values(), default=0) >= .6 and not self.stop_wake.is_set():
                            hit = True
                            break
            except Exception as e:
                if not self.stop_wake.is_set():
                    failed(str(e))
            if hit and not self.stop_wake.is_set():
                detected()
        self.wake_thread = threading.Thread(target=loop, daemon=True)
        self.wake_thread.start()

    def pause_wake(self):
        self.stop_wake.set()

    def wait_wake_stopped(self):
        if self.wake_thread:
            self.wake_thread.join(timeout=8)
            if self.wake_thread.is_alive():
                raise RuntimeError('Wake-word microphone is still closing. Try again.')
