"""FastAPI host: serves the WebGL HUD and streams pipeline events over a websocket."""
import asyncio, json, threading, yaml
from fastapi import Request, HTTPException, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

from core.bus import BUS
from core.audit import Audit

CFG = yaml.safe_load(open("config.yaml", encoding="utf-8"))
app = FastAPI(title="JARVIS-6")
app.mount("/static", StaticFiles(directory="web"), name="static")
ORCH = {"ref": None}
AUDIT = Audit(CFG)


PORT = CFG["server"]["port"]
HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}


def local(headers):
    host = headers.get("host")
    return host in HOSTS and headers.get("origin", "http://" + str(host)) == "http://" + str(host)


@app.middleware("http")
async def protect(request: Request, call_next):
    if not local(request.headers) or (request.method=="POST" and request.headers.get("x-jarvis")!="1"):
        from fastapi import Response
        return Response(status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return FileResponse("web/index.html")


@app.get("/api/config")
def config():
    return {"llm": CFG["llm"]["model"], "stt": CFG["stt"]["model"], "tts": CFG["tts"]["engine"]}

@app.get("/api/audit")
def audit():
    return {"enabled": AUDIT.enabled, "records": AUDIT.read(CFG.get("audit", {}).get("max_api_records", 500))}

@app.get("/api/audit/export")
def audit_export():
    import csv, io
    records = AUDIT.read(5000)
    fields = sorted({k for r in records for k in r.keys()})
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    from fastapi.responses import Response
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="jarvis-audit.csv"'},
    )


@app.get("/api/status")
def status():
    import psutil
    o = ORCH["ref"]
    if not o:
        return {"demo":True}
    return dict(state=o.state,mic=o.audio.name,muted=o.muted,voice=o.tts.enabled,
                error=o.input_error,online=o.llm.online,device=o.stt.device,
                enrolled=o.speaker.reference is not None,pending=o.pending,
                cpu=psutil.cpu_percent(),ram=psutil.virtual_memory().percent,
                gpu=round(o.metrics.vram_gb(),2),last=o.last)


@app.post("/api/{action}")
def command(action:str, data:dict):
    o = ORCH["ref"]
    if not o:
        raise HTTPException(409,"Preview only")
    if action=="ask" and isinstance(data.get("text"),str) and data["text"].strip():
        o.submit(data["text"].strip()[:3000])
    elif action=="wake":
        try:
            o.wake_now()
        except ValueError as exc:
            raise HTTPException(409,str(exc))
    elif action=="cancel":
        o.cancel()
    elif action=="mute":
        o.muted = not o.muted
        o.cancel()
    elif action=="voice":
        o.tts.enabled = not o.tts.enabled
        if not o.tts.enabled:
            o.tts.stop()
    elif action=="confirm":
        if not o.confirm(data.get("id"),data.get("yes") is True):
            raise HTTPException(409,"Approval expired")
    else:
        raise HTTPException(400,"Unknown command")
    return {"ok":True}


@app.websocket("/ws")
async def ws(sock: WebSocket):
    if not local(sock.headers):
        await sock.close()
        return
    await sock.accept()
    q = BUS.subscribe()
    try:
        while True:
            try:
                await sock.send_json(await asyncio.wait_for(q.get(),timeout=5))
            except asyncio.TimeoutError:
                await sock.send_json({"channel":"ping"})
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        BUS.unsubscribe(q)


def services(o):
    import os, subprocess, time, shutil
    started = False
    while True:
        if not o.llm.probe() and not started and shutil.which("ollama") and not o.llm.models:
            started = True
            env = dict(os.environ,OLLAMA_HOST=o.llm.base,OLLAMA_NO_CLOUD="1",
                       OLLAMA_MAX_LOADED_MODELS="1",OLLAMA_MODELS=os.path.expanduser("~/.ollama/models"))
            subprocess.Popen(["ollama","serve"],env=env,creationflags=subprocess.CREATE_NO_WINDOW,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        time.sleep(8)


def start(orchestrator=None):
    ORCH["ref"] = orchestrator
    if orchestrator:
        threading.Thread(target=orchestrator.run_forever, daemon=True).start()
        threading.Thread(target=services,args=(orchestrator,),daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
