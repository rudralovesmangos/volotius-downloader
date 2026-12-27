import html
import json
import os
import re
import shutil
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests
import yt_dlp

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
EXT = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
    "image/bmp": "bmp",
    "image/svg+xml": "svg",
}
VEXT = (".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".flv")
MEXT = set(VEXT) | set(EXT.values()) | {"jpeg"}


def pr(t=""):
    print(t, flush=True)


def ask(t):
    return input(t).strip().strip('"')


def clr():
    os.system("cls" if os.name == "nt" else "clear")


def hlp():
    pr("commands:")
    pr("  help                  show commands")
    pr("  clear                 clear screen")
    pr("  exit                  quit")
    pr("  download              download pfp, video, or photo")


def dm():
    pr("what: pfp / video / photo")
    m = ask("> ").lower()
    if m in ("pfp", "video", "photo"):
        return m
    pr("unknown type. pick pfp, video, or photo.")
    return None


def du(k):
    u = ask(f"{k} link: ")
    if not u:
        pr("no link given.")
        return None, None
    p = ask("download path: ")
    return u, (p or os.getcwd())


def fp(p, nm, e):
    q = Path(p).expanduser()
    if q.suffix.lower().lstrip(".") in MEXT:
        q.parent.mkdir(parents=True, exist_ok=True)
        return q
    q.mkdir(parents=True, exist_ok=True)
    return q / f"{nm}.{e}"


def chp(u):
    u = u.strip()
    if re.fullmatch(r"UC[\w-]{22}", u):
        return "https://www.youtube.com/channel/" + u
    if u.startswith("@"):
        return "https://www.youtube.com/" + u
    if not u.startswith("http"):
        u = "https://" + u
    p = urlparse(u)
    if "youtube.com" not in p.netloc and "m.youtube.com" not in p.netloc:
        raise ValueError("not a youtube link")
    s = [x for x in p.path.split("/") if x]
    if not s:
        raise ValueError("no channel in link")
    return "https://www.youtube.com/" + "/".join(s[:2])


def ava(u):
    r = requests.get(chp(u), headers=UA, timeout=25)
    r.raise_for_status()
    m = re.search(r'"avatar"\s*:\s*\{"thumbnails"\s*:\s*(\[.*?\])', r.text)
    if m:
        th = json.loads(m.group(1))
        if th:
            return max(th, key=lambda x: x.get("width", 0) * x.get("height", 0))["url"]
    m = re.search(r'itemprop="thumbnailUrl"\s+href="([^"]+)"', r.text)
    if m:
        return html.unescape(m.group(1))
    raise ValueError("avatar not found on page")


def getimg(u):
    r = requests.get(u, headers=UA, timeout=30)
    r.raise_for_status()
    ct = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
    if ct in EXT:
        e = EXT[ct]
    else:
        e = Path(unquote(urlparse(u).path)).suffix.lstrip(".").lower()
        if e not in EXT.values():
            if not ct.startswith("image/"):
                raise ValueError(f"not an image ({ct or 'unknown type'})")
            e = ct.split("/")[-1]
    if len(r.content) < 64:
        raise ValueError("empty image")
    return r.content, e


def nmof(u, dflt):
    s = Path(unquote(urlparse(u).path)).stem
    return re.sub(r"[^\w.-]+", "_", s).strip("_") or dflt


def pfp():
    u, p = du("youtube channel")
    if not u:
        return
    try:
        b, e = getimg(ava(u))
        f = fp(p, nmof(chp(u), "channel") + "_pfp", e)
        f.write_bytes(b)
        pr("saved: " + str(f))
    except Exception as ex:
        pr("pfp failed: " + str(ex))


def postimg(u):
    r = requests.get(u, headers=UA, timeout=25)
    r.raise_for_status()
    m = re.search(r'<meta property="og:image" content="([^"]+)"', r.text)
    if m:
        return html.unescape(m.group(1))
    raise ValueError("no photo found on page")


def photo():
    u, p = du("photo")
    if not u:
        return
    try:
        if not u.startswith("http"):
            u = "https://" + u
        if "youtube.com" in u or "youtu.be" in u:
            u = postimg(u)
        b, e = getimg(u)
        f = fp(p, nmof(u, "photo"), e)
        f.write_bytes(b)
        pr("saved: " + str(f))
    except Exception as ex:
        pr("photo failed: " + str(ex))


def vtpl(p):
    q = Path(p).expanduser()
    if q.suffix.lower() in VEXT:
        q.parent.mkdir(parents=True, exist_ok=True)
        return str(q.with_suffix("")) + ".%(ext)s"
    q.mkdir(parents=True, exist_ok=True)
    return str(q / "%(title)s [%(id)s].%(ext)s")


def jsc():
    p = shutil.which("node")
    return {"node": {"path": p}} if p else {}


def vid():
    u, p = du("video")
    if not u:
        return
    o = {
        "format": "bestvideo*+bestaudio/best/best",
        "merge_output_format": "mp4",
        "outtmpl": vtpl(p),
        "js_runtimes": jsc(),
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 3,
    }
    try:
        with yt_dlp.YoutubeDL(o) as y:
            i = y.extract_info(u, download=True)
        pr("saved: " + (i.get("title") or u))
    except Exception as ex:
        pr("video failed: " + str(ex))


def main():
    pr("volotius downloader")
    pr("type help for commands.")
    while True:
        try:
            c = ask("> ").lower()
        except (EOFError, KeyboardInterrupt):
            pr("bye.")
            return
        if not c:
            continue
        if c in ("exit", "quit"):
            pr("bye.")
            return
        if c == "help":
            hlp()
        elif c == "clear":
            clr()
        elif c == "download":
            m = dm()
            if m == "pfp":
                pfp()
            elif m == "video":
                vid()
            elif m == "photo":
                photo()
        else:
            pr("unknown command. type help.")


if __name__ == "__main__":
    main()
