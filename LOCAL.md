# Jarvis on Windows

Double-click **run.bat** or use Ctrl+Shift+B in VS Code. Open http://127.0.0.1:8765 if the dashboard does not open automatically. Keep the console running. Ctrl+C stops Jarvis. Close any older instance before restarting. The separate Ollama service can stay running.

## Voice and privacy

Say **Hey Jarvis**, wait for Listening and speak, or click the orb. Ctrl+Space and Escape work while the page has focus. The voice button switches spoken replies on or off. Mute stops microphone capture. The assistant listens for a follow-up for five seconds after a spoken turn. Set follow_up_seconds to zero in config.yaml to disable this. Mini view uses picture-in-picture where supported and a separate window elsewhere. It may appear in screen shares.

Run **Enroll voice.cmd** in a quiet room with the assistant closed, then restart it. Only the local voiceprint is saved. Unverified speech cannot access private tools. Typed private actions require explicit dashboard approval. Inspect the entire request before approving shell commands or changes. Cancel cannot reverse a tool once started. Keep this service on your own unlocked machine. Local programs can access the loopback API. Voice identification is fallible and does not unlock Windows.

## Commands and limits

- **Open VS Code**, **set a timer for 5 minutes**, **start a pomodoro**, **alarm at 7:30 am**, **system status**. CPU temperature needs LibreHardwareMonitor WMI. Other readings depend on Windows drivers.
- **Read my screen**, **explain the error on my screen**, **explain clipboard**. Windows OCR uses the primary desktop at capture time. Minimize the dashboard for a clear view. Copy code with Ctrl+C first. OCR accuracy varies, especially on handwriting.
- **Index my documents** indexes data/library, core and tools. Put PDFs and text files there or edit rag.roots. **Ask my documents how audio works** returns excerpts or a grounded reply. **Remember that ...** and **recall ...** use MiniLM + Chroma. Conversation archiving and training logs are off by default. Local data is not encrypted.
- **Git status**, **git stage filename**, **git commit message** target this checkout. **Coding mode write a Python parser** uses the optional Qwen model if installed. Review generated code before applying it. Browser, GUI, file, shell and Home Assistant tools are available to model routing. Model-selected actions vary. Multi-step macros need explicit review.
- **Weather in Delhi**, **latest news**, **brief me in Mumbai**, **search YouTube for ...**, **summarize video URL**, web search and sports lookups need internet. Search results are not verified scores. Media controls target the active Windows media session.
- **Check my mail** reads unread headers. **Draft email to name@example.com saying hello** holds a draft in memory. **Send my draft** shows the recipient and content for approval. Configure MAIL_USER and MAIL_PASSWORD in the ignored .env file with an app password and optional IMAP_HOST and SMTP_HOST (Gmail defaults). **Telegram hello** requires TELEGRAM_TOKEN and TELEGRAM_CHAT_ID. Enable Home Assistant and set HA_TOKEN only with your own server.
- **Read this on camera** uses OCR. **Identify this on camera** needs ollama pull moondream. **Start desk mode** monitors the webcam locally and requests pause after a sustained open palm or absence. **Stop desk mode** releases it. Camera access is optional. Gesture weights must be in models/gesture.task.
- This build uses Kokoro English speech and multilingual Whisper. There is no voice cloning. Custom wake words require a trained ONNX model. Output starts after text generation, and “Hey Jarvis” interrupts playback. There is no guarantee of instant cancellation of pending inference or an OS operation.

## Fresh checkout

The configured computer uses a private Python 3.11 runtime in .runtime and existing packages from .venv. On a new machine create a Python 3.11 .venv and install requirements.txt. Install Ollama, then run **ollama pull llama3.2:3b-instruct-q4_K_M**. Optional **ollama pull qwen2.5-coder:7b**. First inference may take minutes. Use Edge for browser actions. Configure the Windows default input before launching.

Provision models online once from the project folder using the virtual environment, before run.bat sets offline mode.

~~~powershell
python -c "from openwakeword import utils; utils.download_models(['hey_jarvis'])"
python -c "from faster_whisper import WhisperModel; WhisperModel('small',device='cpu',compute_type='int8')"
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
Invoke-WebRequest https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx -OutFile models/kokoro-v1.0.onnx
Invoke-WebRequest https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin -OutFile models/voices-v1.0.bin
Invoke-WebRequest https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task -OutFile models/gesture.task
python -m unittest discover -s tests
~~~

No weights, credentials or runtime logs are included in the changes.
