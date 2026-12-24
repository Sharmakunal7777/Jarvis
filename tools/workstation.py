"""Local, bounded Windows actions. No user input is interpolated into shell commands."""
import asyncio
import json
import os
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

from tools.registry import tool

S = {"type": "string"}
OPTION = {"type": "string", "required": False}


def ps(script):
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                           "$ErrorActionPreference='Stop'\n" + script], capture_output=True,
                          text=True, timeout=20, check=True).stdout.strip()


def launch(app):
    name = app.lower().strip()
    aliases = {"calculator": "calc", "file explorer": "explorer", "paint": "mspaint",
               "microsoft edge": "msedge", "edge": "msedge", "google chrome": "chrome",
               "vs code": "code", "visual studio code": "code", "vscode": "code"}
    key = aliases.get(name, name)
    if key == "code":
        os.startfile(str(Path.home() / "AppData/Local/Programs/Microsoft VS Code/Code.exe"))
    elif key in ("notepad", "calc", "explorer", "mspaint", "msedge", "chrome"):
        os.startfile(key + ".exe")
    else:
        apps = json.loads(ps("Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"))
        matches = [a for a in apps if a["Name"].casefold() == key.casefold()]
        if len(matches) != 1:
            raise ValueError("Use the exact name in your Windows Start menu.")
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + matches[0]["AppID"]])


@tool("pc.diagnostics", "Report OS usage and hardware sensors.", {})
def diagnostics(ctx):
    from tools.system import status
    parts = [status(ctx)]
    m = ctx["metrics"]
    if m and m._nvml:
        parts.append(f"GPU {m._nvml.nvmlDeviceGetTemperature(m._gpu, 0)} °C")
    for label, query in (
        ("CPU", "(Get-CimInstance -Namespace root/LibreHardwareMonitor -Class Sensor | Where-Object {$_.SensorType -eq 'Temperature' -and $_.Name -eq 'CPU Package'} | Select-Object -First 1).Value"),
        ("Battery health", "$d=(Get-CimInstance -Namespace root/wmi -Class BatteryStaticData | Select-Object -First 1).DesignedCapacity\n$f=(Get-CimInstance -Namespace root/wmi -Class BatteryFullChargedCapacity | Select-Object -First 1).FullChargedCapacity\nif ($d -and $f) {[math]::Round(100*$f/$d)}")):
        try:
            v = ps(query)
            if v:
                parts.append(label + " " + v + (" °C" if label=="CPU" else "%"))
        except subprocess.SubprocessError:
            pass
    return ". ".join(parts)


@tool("pc.window", "Control one window by a unique title.", {"action": S, "title": S}, True, True)
def window(action, title, ctx):
    import pygetwindow as gw
    import pyautogui
    windows = gw.getWindowsWithTitle(title)
    if len(windows) != 1:
        return "I need a unique window title."
    w = windows[0]
    if action in ("minimize","maximize","close"):
        getattr(w, action)()
    elif action in ("switch to","focus","snap left","snap right"):
        w.restore()
        w.activate()
        if action.startswith("snap"):
            pyautogui.hotkey("win", action.split()[1])
    else:
        return "Unsupported window command."
    return f"Requested {action} for {title}."


@tool("desktop.macro", "Run a JSON array of up to 8 reviewed click, hotkey or type_text steps with args.",
      {"steps": {"type":"array", "items":{"type":"object"}}}, True, True)
def macro(steps, ctx):
    from tools.registry import click, hotkey, type_text
    commands = {"click":click, "hotkey":hotkey, "type_text":type_text}
    if not 1 <= len(steps) <= 8 or any(s.get("action") not in commands for s in steps):
        return "Invalid macro."
    for s in steps:
        if ctx["cancel"].wait(0.5):
            return "Macro stopped."
        commands[s["action"]](**s["args"])
    return "Macro completed."


async def radio(name, state):
    from winrt.windows.devices.radios import Radio, RadioKind, RadioState, RadioAccessStatus
    if await Radio.request_access_async() != RadioAccessStatus.ALLOWED:
        return "Windows denied radio control."
    kind = {"wifi":RadioKind.WI_FI, "bluetooth":RadioKind.BLUETOOTH}[name]
    for r in await Radio.get_radios_async():
        if r.kind == kind:
            result = await r.set_state_async(RadioState.ON if state=="on" else RadioState.OFF)
            return f"{name} request: {result.name}"
    return "Radio unavailable."


@tool("pc.setting", "Set brightness, volume, WiFi or Bluetooth.", {"setting":S, "value":S}, True, True)
def setting(setting, value, ctx):
    name = setting.lower().replace("-", "")
    if name in ("wifi","bluetooth") and value.lower() in ("on","off"):
        return asyncio.run(radio(name, value.lower()))
    if not 0 <= int(value) <= 100:
        return "Choose 0 to 100."
    if name == "brightness":
        import screen_brightness_control as sbc
        sbc.set_brightness(int(value))
        return f"Brightness {value}%."
    if name == "volume":
        from tools.system import volume
        return volume(int(value))
    return "Unknown setting."


@tool("pc.plan", "Switch Windows power scheme.", {"value":S}, True, True)
def plan(value, ctx):
    scheme = {"performance":"SCHEME_MIN", "balanced":"SCHEME_BALANCED", "saver":"SCHEME_MAX"}[value.lower()]
    subprocess.run(["powercfg", "/setactive", scheme], check=True)
    return f"Power plan set to {value}."


async def transport(action):
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    session = (await Manager.request_async()).get_current_session()
    if not session:
        return "No active media session."
    funcs = {"pause":session.try_pause_async, "resume":session.try_play_async,
             "next":session.try_skip_next_async, "previous":session.try_skip_previous_async}
    return "Media command accepted." if await funcs[action]() else "Media command declined."


@tool("pc.media", "Control the current Windows media session or mute.", {"action":S}, privileged=True)
def media(action, ctx=None):
    if action in ("mute", "unmute"):
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        device = AudioUtilities.GetSpeakers().Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        cast(device, POINTER(IAudioEndpointVolume)).SetMute(int(action=="mute"), None)
        return "Muted." if action=="mute" else "Unmuted."
    return asyncio.run(transport(action))


@tool("files.pack", "Zip, unzip or organize a folder by extension.", {"action":S, "path":S}, True, True)
def pack(action, path, ctx):
    src = Path(path).expanduser().resolve(strict=True)
    if src == Path(src.anchor) or src in Path.cwd().parents or src == Path.cwd():
        return "Choose a specific work folder."
    if action == "unzip":
        dest = src.with_suffix("")
        with zipfile.ZipFile(src) as z:
            if sum(i.file_size for i in z.infolist()) > 500_000_000 or len(z.infolist()) > 5000:
                return "Archive exceeds the local limit."
            for member in z.namelist():
                if ":" in member or not (dest/member).resolve().is_relative_to(dest):
                    return "Unsafe archive path."
            dest.mkdir(exist_ok=False)
            z.extractall(dest)
        return f"Extracted to {dest}"
    if action == "zip":
        target = src.with_name(src.name+".zip")
        with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as z:
            for p in src.rglob("*") if src.is_dir() else [src]:
                if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(src):
                    z.write(p, p.relative_to(src.parent))
        return f"Created {target}"
    if action != "organize" or not src.is_dir():
        raise ValueError("Select a folder.")
    n = 0
    for p in list(src.iterdir()):
        if not p.is_file() or p.is_symlink() or p.name.startswith("."):
            continue
        dest = src / (p.suffix[1:].lower() or "other")
        if dest.is_file() or dest.is_symlink() or not dest.resolve().is_relative_to(src) or (dest/p.name).exists():
            continue
        dest.mkdir(exist_ok=True)
        p.rename(dest/p.name)
        n += 1
    return f"Organized {n} files."


@tool("dev.status", "Git status in the Jarvis project.", {}, privileged=True)
def status(ctx):
    return subprocess.check_output(["git","status","--short","--branch"], text=True)[:2500]


@tool("dev.stage", "Stage one specific file in this project.", {"path":S}, True, True)
def stage(path, ctx):
    file = Path(path).resolve(strict=True)
    if not file.is_file() or not file.is_relative_to(Path.cwd()) or file.name.startswith(".env"):
        return "Select a project source file."
    subprocess.run(["git","--literal-pathspecs","add","--",str(file)],check=True)
    return f"Staged {file.name}."


@tool("dev.commit", "Commit already staged changes.", {"message":S}, True, True)
def commit(message, ctx):
    return subprocess.check_output(["git","commit","-m",message], text=True)[:500]


@tool("dev.clipboard", "Explain or refactor copied code and error traces locally.", {"question":S}, privileged=True)
def clipboard(question, ctx):
    import pyperclip
    content = pyperclip.paste()
    return ctx["llm"].local_answer(question, content) if content else "Copy text first with Ctrl+C."


@tool("dev.code", "Use the optional coding model; fall back to the daily model.", {"prompt":S})
def code(prompt, ctx):
    llm = ctx["llm"]
    model = llm.c["coding_model"]
    return llm.local_answer(prompt, model=model if model in llm.models else llm.c["model"])


@tool("memory.save", "Save a preference locally.", {"value":S}, privileged=True)
def save(value, ctx):
    ctx["memory"].archival_insert(value)
    ctx["memory"].core_memory_append("user", value)
    return "Saved to local memory."
