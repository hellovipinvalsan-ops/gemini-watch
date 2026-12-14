r"""
gemini_watch.py - let Claude "watch" and "listen" through Google Gemini.  (v4, 15 Dec 2026)

Sends a video or audio file, a YouTube link, or an Instagram/TikTok/other
video link to Gemini with a question, prints Gemini's answer, and saves it
as a numbered notes file (never overwrites an earlier answer).
The uploaded copy is deleted from Google's servers when done.

Usage:
  python gemini_watch.py "C:\path\video.mp4"
  python gemini_watch.py "C:\path\video.mp4" "List every cut with timestamps"
  python gemini_watch.py "https://www.youtube.com/watch?v=..." "Summarise this"
  python gemini_watch.py "https://www.instagram.com/reel/ABC123/" --frames
  python gemini_watch.py --clean "https://www.instagram.com/reel/ABC123/"
  python gemini_watch.py --list-models
Options:
  --model NAME   try this model first (default order: gemini-3.8-flash,
                 gemini-4-hydrogen, gemini-3.5-flash)
  --frames       also save a still at each key moment, plus one contact sheet
  --dir FOLDER   where to keep a link's download, notes and stills
                 (default: %USERPROFILE%\.gemini-video\work\<site>-<id>)
  --clean SRC    delete the video files this script downloaded for a link or
                 folder. Notes, stills and your own files are never touched.
  --no-save      do not write a notes file

Links other than YouTube are downloaded once with yt-dlp and reused on later
runs, so a video can be asked about many times. Run --clean when the work is done.

Run it with  python -E -P gemini_watch.py ...  (safe mode that still finds your
installed libraries). Do not use python -I: it hides them and the script crashes.

API key: set the GEMINI_API_KEY environment variable, or put the key alone
in the file  %USERPROFILE%\.gemini-video\key.txt
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from google import genai
from google.genai import errors, types

HOME = Path.home() / ".gemini-video"
KEY_FILE = HOME / "key.txt"
WORK_ROOT = HOME / "work"
MARKER = ".downloaded-by-gemini-watch.json"
# tried in this order; if all are busy, wait and go round again
CHAIN = ["gemini-3.8-flash", "gemini-4-hydrogen", "gemini-3.5-flash"]
ROUND_WAITS = [20, 40]          # seconds to wait before round 2 and round 3
RETRY_DEADLINE = 200            # stop retrying after this many seconds (tool timeout is ~5 min)
DEFAULT_PROMPT = (
    "Watch and listen to this whole file carefully. Give:\n"
    "1. A short summary.\n"
    "2. A timeline of scenes/shots with timestamps (mm:ss): what is on screen, "
    "camera movement, any on-screen text.\n"
    "3. Audio: speech (transcribe it, note the language), music (style, mood, "
    "tempo), sound effects, and audio quality issues.\n"
    "4. Anything that looks or sounds like a mistake (bad cuts, typos, sync "
    "problems, clipping, silence).\n"
    "Be factual. If you are unsure about something, say so."
)
FRAMES_ASK = (
    "\n\nAt the very end of your answer, on its own line, write KEY_MOMENTS: "
    "followed by the time in seconds (one decimal) of the single best frame for "
    "each main point, comma-separated, in order. Example: KEY_MOMENTS: 2.0, 5.3, 9.5"
)


def get_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key and KEY_FILE.exists():
        key = KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit(f"No Gemini API key found. Set GEMINI_API_KEY or create {KEY_FILE}")
    return key


def say(msg):
    print(msg, file=sys.stderr, flush=True)


# ---------- links ----------

def is_url(s):
    return s.lower().startswith(("http://", "https://"))


def is_youtube(url):
    host = urlparse(url).netloc.lower()
    return "youtube.com" in host or "youtu.be" in host


def link_id(url):
    """Short folder name for a link, e.g. instagram-ABC123."""
    p = urlparse(url)
    host = re.sub(r"^(www|m|vm)\.", "", p.netloc.lower())
    site = host.split(".")[0] or "link"
    if site == "youtu":
        site = "youtube"
    vid = None
    if "youtu.be" in host:
        vid = p.path.strip("/").split("/")[0]
    elif "youtube.com" in host:
        vid = parse_qs(p.query).get("v", [None])[0]
        if not vid:
            m = re.search(r"/(?:shorts|live|embed)/([\w-]+)", p.path)
            vid = m.group(1) if m else None
    else:
        m = re.search(r"/(?:reel|reels|p|tv|video|v)/([\w-]+)", p.path)
        vid = m.group(1) if m else None
    if not vid:
        vid = hashlib.sha1(url.encode()).hexdigest()[:10]
    return f"{site}-{vid}"


def work_dir_for(url, chosen):
    d = Path(chosen) if chosen else WORK_ROOT / link_id(url)
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_marker(folder):
    f = folder / MARKER
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def download(url, folder):
    """Download once with yt-dlp; reuse the file on later runs."""
    mk = read_marker(folder)
    for name in mk.get("files", []):
        if (folder / name).exists() and not name.endswith(".json"):
            say(f"Reusing earlier download: {folder / name}")
            return folder / name
    say(f"Downloading {url} ...")
    before = set(os.listdir(folder))
    cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "-f", "bv*+ba/b",
           "--merge-output-format", "mp4", "-o", str(folder / "video.%(ext)s"), url]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    new = sorted(set(os.listdir(folder)) - before)
    vids = [n for n in new if n.startswith("video.") and not n.endswith((".part", ".ytdl"))]
    if r.returncode != 0 or not vids:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
        sys.exit("Could not download this link (it may be private or need a login).\n" + "\n".join(tail))
    (folder / MARKER).write_text(json.dumps({"url": url, "files": new,
                                              "downloaded": datetime.now().isoformat(timespec="seconds")},
                                             indent=1), encoding="utf-8")
    say(f"Saved video to {folder / vids[0]}")
    return folder / vids[0]


def clean(src, chosen):
    folder = Path(src) if not is_url(src) else (Path(chosen) if chosen else WORK_ROOT / link_id(src))
    if folder.is_file():
        folder = folder.parent
    mk = read_marker(folder)
    if not mk:
        say(f"Nothing to clean in {folder}: no files there were downloaded by this script.")
        return
    gone = []
    for name in mk.get("files", []):
        f = folder / name
        if f.is_file():
            f.unlink()
            gone.append(name)
    (folder / MARKER).unlink()
    say(f"Deleted {len(gone)} downloaded file(s) in {folder}: {', '.join(gone) or 'none left'}. "
        "Notes and stills kept.")


# ---------- notes and stills ----------

def next_notes_path(folder, stem):
    n = 1
    while (folder / f"{stem}.gemini-{n:02d}.md").exists():
        n += 1
    return folder / f"{stem}.gemini-{n:02d}.md", n


def grab_frames(video, text, folder, stem, n):
    m = re.search(r"KEY_MOMENTS:\s*([\d.,\s]+)", text)
    if not m:
        say("Gemini gave no KEY_MOMENTS line, so no stills were taken.")
        return None
    times = [float(t) for t in re.findall(r"\d+(?:\.\d+)?", m.group(1))]
    ff = shutil.which("ffmpeg")
    if not ff or not times:
        say("ffmpeg not found, so no stills were taken." if not ff else "No times found.")
        return None
    out = folder / f"{stem}.gemini-{n:02d}-frames"
    out.mkdir(exist_ok=True)
    for i, t in enumerate(times, 1):
        subprocess.run([ff, "-v", "error", "-y", "-ss", str(t), "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=540:-1", str(out / f"{i:02d}.jpg")])
    cols = min(len(times), 6)
    rows = (len(times) + cols - 1) // cols
    subprocess.run([ff, "-v", "error", "-y", "-i", str(out / "%02d.jpg"),
                    "-vf", f"scale=270:-1,tile={cols}x{rows}", "-frames:v", "1", str(out / "contact-sheet.jpg")])
    for i, t in enumerate(times, 1):
        src = out / f"{i:02d}.jpg"
        if src.exists():
            src.rename(out / f"{i:02d}_{t:.1f}s.jpg")
    say(f"Saved {len(times)} stills and a contact sheet to {out}")
    return out


# ---------- Gemini ----------

def answer_text(resp):
    """The answer only, without Gemini's hidden 'thought' parts."""
    try:
        parts = resp.candidates[0].content.parts or []
        text = "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))
    except Exception:
        text = ""
    return (text or resp.text or "(no answer returned)").strip()


def ask(client, media, prompt, first):
    chain = [first] + [m for m in CHAIN if m != first] if first else list(CHAIN)
    start, dead, quota = time.time(), set(), set()
    for rnd in range(len(ROUND_WAITS) + 1):
        if rnd:
            wait = ROUND_WAITS[rnd - 1]
            if time.time() - start + wait > RETRY_DEADLINE:
                break
            say(f"All models busy. Waiting {wait} s, then trying again (round {rnd + 1}) ...")
            time.sleep(wait)
        for m in chain:
            if m in dead or m in quota:
                continue
            try:
                say(f"Asking {m} ...")
                resp = client.models.generate_content(model=m, contents=[media, prompt])
                return answer_text(resp), m
            except (errors.ServerError, errors.ClientError) as e:
                code = getattr(e, "code", None)
                if code == 404:
                    dead.add(m); say(f"  {m} not found (404), skipping it.")
                elif code == 429:
                    quota.add(m); say(f"  {m} limit reached (429), skipping it.")
                elif code in (500, 503):
                    say(f"  {m} busy ({code}).")
                else:
                    raise
        if all(m in dead or m in quota for m in chain):
            break
    if quota:
        sys.exit("Gemini usage limit reached on the available models. Try again later "
                 "or check the key's quota at https://aistudio.google.com/")
    sys.exit("All Gemini models are busy right now. Try again in a few minutes.")


def main():
    # show every symbol (arrows, emoji, Arabic) on Windows instead of crashing
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = sys.argv[1:]
    model, save, frames, chosen_dir = None, True, False, None

    def take(flag):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                sys.exit(f"{flag} needs a value")
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return None

    def flag(name):
        if name in args:
            args.remove(name)
            return True
        return False

    model = take("--model")
    chosen_dir = take("--dir")
    to_clean = take("--clean")
    frames = flag("--frames")
    save = not flag("--no-save")
    flag("--pro")  # old option, kept so old commands still run

    if to_clean:
        clean(to_clean, chosen_dir)
        return
    if flag("--list-models"):
        client = genai.Client(api_key=get_key())
        for m in client.models.list():
            if "generateContent" in (m.supported_actions or []):
                print(m.name)
        return
    if not args:
        sys.exit(__doc__)

    source = args[0]
    prompt = args[1] if len(args) > 1 else DEFAULT_PROMPT
    if frames:
        prompt += FRAMES_ASK
    client = genai.Client(api_key=get_key())
    uploaded, video, folder, stem = None, None, None, None

    if is_url(source):
        folder = work_dir_for(source, chosen_dir)
        stem = link_id(source)
        if is_youtube(source) and not frames:
            media = types.Part(file_data=types.FileData(file_uri=source))
        else:
            video = download(source, folder)
    else:
        video = Path(source)
        if not video.exists():
            sys.exit(f"File not found: {video}")
        folder, stem = video.parent, video.stem

    if video is not None and not (is_youtube(source) and not frames):
        say(f"Uploading {video.name} ...")
        uploaded = client.files.upload(file=str(video))
        while uploaded.state and uploaded.state.name == "PROCESSING":
            time.sleep(3)
            uploaded = client.files.get(name=uploaded.name)
        if uploaded.state and uploaded.state.name == "FAILED":
            sys.exit("Gemini could not process this file.")
        media = uploaded

    try:
        text, model = ask(client, media, prompt, model)
    finally:
        if uploaded is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass

    # save first, so the answer is never lost even if showing it fails
    if save:
        out, n = next_notes_path(folder, stem)
        out.write_text(f"# Gemini notes: {stem}\n\nSource: {source}\nModel: {model}\n"
                       f"Date: {datetime.now():%Y-%m-%d %H:%M}\n\nQuestion: {prompt}\n\n---\n\n{text}\n",
                       encoding="utf-8")
        say(f"\nSaved to {out}")
        if frames and video is not None:
            grab_frames(video, text, folder, stem, n)
    print(text)


if __name__ == "__main__":
    main()
