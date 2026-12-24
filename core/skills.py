"""Route common requests without a model. Restrict schema size for the 3B model."""
import re
import time

# Full matches prevent accidentally executing a command quoted in a question.
ROUTES = [
    (r"(?:system status|diagnostics|pc status|how is my (?:laptop|pc)|battery health)", "pc.diagnostics"),
    (r"(?:read|scan|explain|summarize|summarise|describe)(?: what's on)? (?:my |the )?screen|what.*(?:error|on my screen).*", "vision.analyze_screen"),
    (r"(?:read|summarize|translate|explain|refactor).*(?:clipboard|selected code|selection|stack trace)", "dev.clipboard"),
    (r"(?:git )?status of (?:my |the )?repo|git status", "dev.status"),
    (r"git stage (?P<path>.+)", "dev.stage"),
    (r"git commit (?:with message )?(?P<message>.+)", "dev.commit"),
    (r"(?:coding mode|code mode)[: ]+(?P<prompt>.+)", "dev.code"),
    (r"(?:what do you see|identify this|read this|translate this|summarize this)(?: on camera| with webcam)", "vision.camera"),
    (r"(?:index|reindex) (?:my )?(?:documents|files|repo|notes)", "docs.reindex"),
    (r"(?:ask my (?:documents|notes|repo)|search (?:my )?(?:documents|notes))[: ]+(?P<query>.+)", "docs.search"),
    (r"(?:find|search for) (?:a |my )?file (?:named )?(?P<query>.+)", "files.find"),
    (r"(?P<action>zip|unzip|organize) (?P<path>.+)", "files.pack"),
    (r"(?:check|show|read)(?: my)?(?: unread)? (?:mail|emails?|inbox)", "mail.unread"),
    (r"draft (?:an )?(?:email|mail) to (?P<to>\S+@\S+) (?:saying |about )?(?P<body>.+)", "mail.draft"),
    (r"send (?:my |the )?(?:email )?draft", "mail.send_draft"),
    (r"(?:telegram|send telegram) (?P<text>.+)", "message.telegram"),
    (r"(?:set |change )?(?:the )?(?P<setting>brightness|volume)(?: to)? (?P<value>\d{1,3})(?:%| percent)?", "pc.setting"),
    (r"(?:turn |switch )?(?P<setting>wi-?fi|bluetooth) (?P<value>on|off)", "pc.setting"),
    (r"(?:set )?power (?:mode|plan)(?: to)? (?P<value>balanced|performance|saver)", "pc.plan"),
    (r"(?P<action>mute|unmute|pause|resume|next|previous)(?: (?:music|audio|media|spotify|track))?", "pc.media"),
    (r"(?P<action>minimize|maximize|snap left|snap right|close|switch to|focus) (?P<title>.+)", "pc.window"),
    (r"(?:open|start|launch) (?P<app>[\w +.-]+)", "desktop.launch_app"),
    (r"(?P<action>lock|sleep|restart|shutdown|shut down)(?: (?:the |my )?(?:pc|computer|laptop))?", "system.power"),
    (r"cancel shutdown", "system.cancel_shutdown"),
    (r"(?:weather|forecast)(?: in| for)? (?P<city>.+)", "live.weather"),
    (r"(?:brief me in|morning briefing for) (?P<city>.+)", "live.brief"),
    (r"(?:latest |today.s )?(?:news|headlines)", "live.news"),
    (r"(?:search youtube for|youtube) (?P<query>.+)", "live.youtube"),
    (r"(?:summarize|summarise) (?:youtube |video )?(?P<url>https?://\S+)", "live.captions"),
    (r"(?:search the web for|web search|look up|google) (?P<query>.+)", "web.search"),
    (r"(?:show|list) (?:my )?(?:reminders|alarms|timers)", "reminder.list"),
    (r"remember that (?P<value>.+)", "memory.save"),
    (r"(?:recall|what do you remember about) (?P<query>.+)", "memory.archival_search"),
]


def route(text, ctx):
    text = re.sub(r"^(?:please |can you |could you )+", "", text.strip(), flags=re.I).rstrip("?.! ")
    t = text.lower()
    if t in ("what time is it", "time", "what's the time", "tell me the time", "समय बताओ"):
        return time.strftime("It's %I:%M %p.")
    if t in ("date", "what's today's date", "what day is it"):
        return time.strftime("Today is %A, %B %d.")
    if t in ("hi", "hello", "hey", "are you there", "are you listening", "yes"):
        return "I'm here. What can I do for you?"
    if t == "start desk mode":
        return "vision.desk", {}
    if t == "stop desk mode":
        ctx.camera_stop.set()
        return "Desk mode stopped."
    if t in ("cancel", "stop", "quiet", "shut up"):
        ctx.cancel()
        return ""
    if t in ("pomodoro", "start a pomodoro", "start focus mode"):
        ctx.proactive.schedule_in(1500, "Focus session complete. Take a five minute break.")
        ctx.proactive.schedule_in(1800, "Your break is over.")
        return "25 minutes of focus, then a five minute break."
    m = re.fullmatch(r"(?:(?:set|start) (?:a )?timer (?:for )?|remind me in )?(\d+) (second|minute|hour)s?(?: timer| to (.+))?", t)
    if m:
        n, unit, task = m.groups()
        if not 1 <= int(n) <= 10000:
            return "Choose a duration from 1 to 10000."
        ctx.proactive.schedule_in(int(n) * {"second":1, "minute":60, "hour":3600}[unit], task or "Time is up.")
        return f"Timer set for {n} {unit}{'' if n == '1' else 's'}."
    m = re.fullmatch(r"(?:set (?:an )?)?alarm (?:for |at )?(\d{1,2})(?::(\d\d))? ?(am|pm)?", t)
    if m:
        h, minute, meridian = m.groups()
        hour = int(h)
        if hour > 23 or int(minute or 0) > 59 or (meridian and not 1 <= hour <= 12):
            return "Invalid alarm time."
        if meridian:
            hour = hour % 12 + (12 if meridian == "pm" else 0)
        clock = f"{hour:02d}:{minute or '00'}"
        now = time.localtime()
        at = time.mktime((*now[:3], hour, int(minute or 0), 0, 0, 0, -1))
        ctx.proactive.schedule_in((at - time.time()) % 86400, f"Your alarm for {clock}.")
        return f"Alarm set for {clock}."
    for pattern, name in ROUTES:
        m = re.fullmatch(pattern, text, flags=re.I)
        if m:
            args = m.groupdict()
            if name in {"vision.analyze_screen","dev.clipboard","vision.camera"}:
                args["question"] = text
            if "action" in args:
                args["action"] = args["action"].lower().replace("shut down", "shutdown")
            if name == "mail.send_draft":
                from tools.connections import draft_details
                return (name, draft_details()) if draft_details() else "There is no email draft."
            return name, args
    if "score" in t and re.search(r"match|cricket|football|live|game", t):
        return "web.search", {"query":text}
    return None


def candidates(text):
    groups = {
        "browser|website|tab|form": "browser.open browser.click browser.type browser.extract browser.press browser.new_tab browser.tabs",
        "smart home|light|thermostat|fan": "homeassistant.call_service",
        "shell|terminal|run command": "desktop.run_command",
        "click|hotkey|type into|paste|macro": "desktop.click desktop.hotkey desktop.type_text desktop.macro",
        "file|folder|directory": "files.find files.open files.move files.recent fs.list fs.read fs.write fs.delete",
        "kill|terminate|frozen|process": "system.kill system.processes",
        "remind|routine|alarm": "reminder.set routine.daily",
        "open|launch|खोल": "desktop.launch_app web.open",
        "weather|forecast|news|search|internet|look up": "live.weather live.news web.search",
        "mail|email": "mail.unread mail.draft",
    }
    return {name for pattern, names in groups.items() if re.search(pattern, text, re.I) for name in names.split()}
