# J.A.R.V.I.S. — Personal Desktop AI Assistant

Version 1.0 | Windows-first Python prototype

A small animated floating orb for personal productivity. Single-click to record a voice command, click again to stop, or wait 12 seconds. Double-click to open text chat. Drag to move. Right-click for settings. Ctrl+Shift+J toggles the floating icon; the system tray icon can always reopen the assistant. Replies are spoken by default; disable speech in Settings for a quiet workspace.

## 1. Install on Windows

Recommended: Windows 11 or Windows 10 version 2004+, 64-bit Python 3.11 or 3.12, at least 8 GB RAM (16 GB preferable), microphone, and sufficient free disk space for models. Internet is needed for setup and cloud mode. A GPU is not required but local answers can be slow on CPU.

1. Clone this repository or extract the entire ZIP (including the `jarvis/` folder) into a normal local folder, e.g. `C:\JARVIS`.
2. Use 64-bit Python 3.11 or 3.12. If neither is installed, get Python from https://www.python.org/downloads/ and enable the Python launcher or select “Add Python to PATH”.
3. Double-click `setup.bat`. It creates an isolated `.venv` and installs the dependencies. If an old `.venv` points to a removed Python, rename it to `.venv-old` first. This does not touch your JARVIS settings or document index.
4. Install Ollama for Windows from https://ollama.com/download/windows. Start Ollama. Open PowerShell and run:

   ```powershell
   ollama pull qwen2.5:3b
   ```

   Optional, for screenshots:

   ```powershell
   ollama pull qwen2.5vl:3b
   ```

   The two models are approximately 1.9 GB and 3.2 GB respectively (model download size, not RAM usage). The default text model is chosen for ordinary laptops; it is not equivalent to a frontier model. You can select another installed model in Settings.
5. Double-click `start.bat`. A glowing orb should appear near the bottom-right of your desktop. Double-click it, type `Hello JARVIS` and send. If you get a connection error, ensure Ollama is running and `ollama list` includes your chosen model.
6. For voice, click the icon, speak, then click again to stop. The first transcription downloads the Whisper model and may take longer. Check Windows microphone permissions if recording fails. Use a headset to keep speech private. English, Telugu and Hindi transcription are selectable (recognition quality varies); speech synthesis uses available Windows voices and may not speak every language naturally.

### Optional: wake phrase

After setup, run `install_wake_word.bat` and enable **Listen for Hey JARVIS** in Settings. It loads an openWakeWord ONNX model locally; say “Hey JARVIS”, wait for the orb to turn green, then speak your command. The wake phrase does not verify your identity. It keeps the microphone active locally when idle, and pauses during assistant work and speech. If wake-word installation or model loading fails, the normal click-to-talk mode still works. Disable it in Settings whenever you want the mic idle.

### Optional: stronger cloud model and web research

Create an API key at https://platform.openai.com/api-keys and configure billing/usage limits if required. API charges are separate from a ChatGPT subscription. In PowerShell, set the key for the current session and launch the app (never commit your real key):

```powershell
$env:OPENAI_API_KEY = "YOUR_API_KEY"
.\.venv\Scripts\python.exe main.py
```

Run this from the extracted project folder. In JARVIS Settings choose `openai`. Set a supported model available to your account (the default is `gpt-4.1-mini`). Enable **Web research** in the chat panel when you need current information. The cloud provider receives your question, recent conversation, and any selected attachment or retrieved passages. Web search is not available in local model mode; instead say `search browser for ...` to open a browser search with confirmation. The local model needs no paid API key after model installation. Keep the default Ollama address on localhost if you want local inference.

## 2. Features and usage

| Feature | How to use |
|---|---|
| Voice or text Q&A, code and writing | Click for voice; double-click for text. Ask naturally. |
| Document assistance | Attach PDF, DOCX, XLSX, PPTX or source/text files. Ask for explanations, summaries or revised content. |
| Screen understanding | Choose Screen, confirm the one-time primary-monitor capture, then ask about it. A vision model is required. Clear attachment when finished. |
| Code editing | Attach a source file and ask for a corrected complete version. Review the answer and use Save as to create a new file. No automatic code execution. |
| Export | Save the last response as text, Markdown, Word, or a supported code/text format. Word export is plain paragraphs, not original formatting. |
| Personal knowledge (lexical RAG) | Add knowledge, choose a file, confirm local storage, then enable retrieval in Settings. SQLite FTS5 ranks relevant excerpts. |
| Conversation memory | Last six question/answer pairs are available during the running session; New chat clears them. The chat is not written to disk. |
| PC actions | Say an exact supported command from the list below. Confirm before anything launches. |

Supported app commands: `open notepad`, `open calculator`, `open file explorer`, `open VS Code`, `open browser`, `open downloads`, `search browser for Python tutorials`. No shell execution, deletion, or unrestricted OS control. Other commands are answered as text, not executed.

Examples: “Write a Java program for Fibonacci without comments”; “Explain this SQL query”; “Rewrite this email professionally”; “Summarize the attached report”; “Explain the error shown on my screen”; “What does my indexed database document say about normalization?”

## 3. Privacy and controls

Capture exclusion is **off by default**. To request it, open Settings and enable Windows capture exclusion. Windows' `SetWindowDisplayAffinity` with `WDA_EXCLUDEFROMCAPTURE` is applied to the orb and conversation panel and verified via the OS getter. It is best-effort, not an absolute security feature. Settings dialogs, menus, other desktop windows, taskbar/tray indicators and audio are not protected by this setting. Screen-sharing/capture applications can behave differently; verify with a test share. The most reliable workflow is sharing only a particular application or using a separate device for private notes. Use assistance only where permitted; never use this feature to misrepresent independent work during interviews, exams or monitored assessments.

No microphone recording is saved by this application. Screen snapshots stay in memory until cleared; file references also stay in memory unless explicitly added to Knowledge. Indexed extracted text and settings live in `%LOCALAPPDATA%\JarvisAssistant`. This database is not encrypted. The clear-knowledge option removes active indexed records; it is not a secure-erasure function. The optional wake-word feature detects a phrase, not a specific speaker. Windows account security protects access to your session; this release has no separate voice authentication. For sensitive content, use local models and keep the local server on loopback. The assistant does not run arbitrary generated code or edit original files automatically.

## 4. Project structure

```text
JARVIS/
  main.py                 Entry point
  jarvis/
    __init__.py           Python package marker
    core.py               AI connectors, retrieval and document utilities
    voice.py              Recording, transcription, speech and optional wake word
    windows.py            Capture privacy, hotkey, allowlisted app actions
    ui.py                 Floating orb, chat panel, settings, background workers
  tests/                  Launcher and original feature tests
  requirements.txt        Main dependencies
  requirements-wake.txt   Optional wake-word dependencies
  setup.bat               Install dependencies
  start.bat               Start assistant
  install_wake_word.bat   Optional wake word setup
  build_exe.bat            Experimental Windows packaging
```

Architecture: voice / text / user-selected reference → assistant controller → local or cloud AI + optional knowledge retrieval → text or speech response. The controller recognizes allowlisted actions separately and requires confirmation before opening programs or URLs.

## 5. Windows startup and packaging

To start when you sign in: press Win+R, enter `shell:startup`, then create a shortcut to `start.bat` in that folder. Remove the shortcut to disable auto-start. No automatic startup change is made by this application.

`build_exe.bat` provides an experimental PyInstaller build in `dist\JARVIS`. This has not been tested on Windows; run from `start.bat` if packaging fails. For this checkout, use the source launcher. The existing root-level `JARVIS.exe` is an older build and is not tested here. A new packaged build needs the entire `dist\JARVIS` folder, including `_internal`, not just the EXE.

## 6. Testing and known limitations

Run from the project folder:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests check source launcher dispatch and the offline knowledge index using a temporary database. No network credentials or model downloads are needed for those checks. Windows GUI, global hotkey, microphone, wake word, live API calls, capture exclusion and packaging require testing on your own Windows system. If an error occurs, the conversation panel should display details. This is a functional prototype source package, not a fully validated production application.

Document handling is text extraction and draft export. It is not an Office editor: no native XLSX/PPTX creation, complex layout-preserving edits, OCR, image editing or arbitrary computer-control agent. PDF extraction works only for selectable text, spreadsheet extraction is capped to 20 sheets, 500 rows and 40 columns per sheet, file extraction to 300,000 characters and each request's reference context to 24,000 characters. Knowledge retrieval is keyword/BM25 rather than embedding-based. Answers depend on the selected model and may contain mistakes. Wake word and Windows text-to-speech quality depend on local hardware and installed voices.

## References

- Windows capture exclusion: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity
- Ollama models: https://ollama.com/library/qwen2.5 and https://ollama.com/library/qwen2.5vl
- OpenAI web search: https://developers.openai.com/api/docs/guides/tools-web-search
- openWakeWord: https://github.com/dscripka/openWakeWord
