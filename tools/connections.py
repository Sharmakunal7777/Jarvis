"""External services run only for an explicit request."""
import os
import ssl
import imaplib
import smtplib
import email
from email.message import EmailMessage
from email.policy import default
from urllib.parse import quote_plus, urlparse, parse_qs
import webbrowser
import httpx
from tools.registry import tool
from tools.workstation import S, OPTION

_draft = {}


def draft_details():
    return _draft.copy()


@tool("mail.unread", "Read five unread subject lines.", {}, privileged=True)
def unread(ctx):
    with imaplib.IMAP4_SSL(os.getenv("IMAP_HOST","imap.gmail.com"), timeout=15) as m:
        m.login(os.environ["MAIL_USER"], os.environ["MAIL_PASSWORD"])
        m.select("INBOX", readonly=True)
        ids = m.search(None,"UNSEEN")[1][0].split()
        rows = []
        for i in reversed(ids[-5:]):
            raw = m.fetch(i,"(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")[1][0][1]
            h = email.message_from_bytes(raw,policy=default)
            rows.append(f"{h['From']} — {h['Subject']}")
        return "\n".join(rows) or "No unread messages."


@tool("mail.draft","Prepare an unsent email.",{"to":S,"body":S,"subject":OPTION},privileged=True)
def draft(to,body,ctx,subject="Message"):
    _draft.update(to=to,body=body,subject=subject)
    return f"Unsent draft to {to}\n{subject}\n{body}"


@tool("mail.send_draft","Send a reviewed draft.",{"to":S,"subject":S,"body":S},True,True)
def send(to,subject,body,ctx):
    if _draft != dict(to=to,subject=subject,body=body):
        return "Draft changed. Review again."
    m = EmailMessage()
    m["From"],m["To"],m["Subject"] = os.environ["MAIL_USER"],to,subject
    m.set_content(body)
    with smtplib.SMTP_SSL(os.getenv("SMTP_HOST","smtp.gmail.com"),465,context=ssl.create_default_context(),timeout=20) as client:
        client.login(m["From"],os.environ["MAIL_PASSWORD"])
        client.send_message(m)
    _draft.clear()
    return "Email submitted."


@tool("message.telegram","Send to the configured Telegram chat.",{"text":S},True,True)
def telegram(text,ctx):
    try:
        r = httpx.post("https://api.telegram.org/bot"+os.environ["TELEGRAM_TOKEN"]+"/sendMessage",
                       json={"chat_id":os.environ["TELEGRAM_CHAT_ID"],"text":text}, timeout=12)
        if r.json()["ok"]:
            return "Message sent."
    except Exception:
        pass
    return "Check Telegram settings. Delivery unconfirmed."


@tool("live.weather","Current weather by city.",{"city":S})
def weather(city,ctx):
    geo = httpx.get("https://geocoding-api.open-meteo.com/v1/search",params={"name":city,"count":1}).json()
    if not geo.get("results"):
        return "City not found."
    p = geo["results"][0]
    data = httpx.get("https://api.open-meteo.com/v1/forecast",params=dict(latitude=p["latitude"],longitude=p["longitude"],
        current="temperature_2m",daily="temperature_2m_max,temperature_2m_min",timezone="auto")).raise_for_status().json()
    return f"{p['name']}: {data['current']['temperature_2m']} °C. High {data['daily']['temperature_2m_max'][0]}, low {data['daily']['temperature_2m_min'][0]}."


@tool("live.news","BBC headlines.",{})
def news(ctx):
    from defusedxml.ElementTree import fromstring
    rss = httpx.get("https://feeds.bbci.co.uk/news/rss.xml",follow_redirects=True).raise_for_status()
    return "\n".join(n.text for n in fromstring(rss.content).findall("./channel/item/title")[:4])


@tool("live.brief","Weather and news.",{"city":S})
def brief(city,ctx):
    return weather(city,ctx)+"\n"+news(ctx)


@tool("live.youtube","Open a video search.",{"query":S})
def youtube(query,ctx):
    webbrowser.open("https://www.youtube.com/results?search_query="+quote_plus(query))
    return "Opened YouTube search."


@tool("live.captions","Summarize available spoken video captions.",{"url":S})
def captions(url,ctx):
    from youtube_transcript_api import YouTubeTranscriptApi
    u = urlparse(url)
    key = u.path.strip("/") if u.hostname=="youtu.be" else parse_qs(u.query)["v"][0]
    snippets = YouTubeTranscriptApi().fetch(key,languages=["en","hi"])
    return ctx["llm"].local_answer("Summarize this talk."," ".join(s.text for s in snippets))
