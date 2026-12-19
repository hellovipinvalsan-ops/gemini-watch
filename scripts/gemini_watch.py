r"""
gemini_watch.py - let Claude "watch" and "listen" through Google Gemini.  (v6, 19 Dec 2026)

Sends one or more videos (files, YouTube links, or Instagram/TikTok/other
links) to Gemini with your questions, saves the answer as a numbered notes
file (never overwrites an earlier one), then prints it.
The uploaded copies are deleted from Google's servers when done.

Usage:
  python gemini_watch.py SOURCE [SOURCE ...] ["question" "question" ...] [options]

  python gemini_watch.py "C:\path\video.mp4" "List every cut with timestamps"
  python gemini_watch.py "https://www.instagram.com/reel/ABC123/" --mode recreate --frames
  python gemini_watch.py LINK1 LINK2 --mode compare
  python gemini_watch.py LINK "What song is it?" "Who is speaking?"
  python gemini_watch.py --clean "https://www.instagram.com/reel/ABC123/"
  python gemini_watch.py --list-models
Options:
  --mode NAME    ready-made job: summarize, research, recreate or compare.
                 Your own questions are added to it.
  --frames       also save 3 stills around each key moment (just before, at,
                 just after) and a contact sheet with one row per moment
  --dir FOLDER   where to keep the notes and stills. Downloaded videos always
                 stay in %USERPROFILE%\.gemini-video\work
  --model NAME   try this model first (default order: gemini-3.8-flash,
                 gemini-4-hydrogen, gemini-3.5-flash)
  --shrink       make a 720p copy of a big video and upload that. The original
                 is never changed. Only after the user says yes.
  --full-size    upload a big video as it is. Only after the user says yes.
  --browser-login NAME   for login-only links: let yt-dlp read the sign-in of
                 this browser (firefox, chrome, edge ...). Ask the user first,
                 every time.
  --clean SRC    delete the video files this script made for a link, file or
                 folder. Notes, stills and your own files are never touched.
  --no-save      do not write a notes file

Links are downloaded once and reused, so a video can be asked about many
times. Downloads not used for 7 days are deleted on the next run.

Exit codes: 3 = big video, ask the user about --shrink or --full-size.
            4 = the link needs a login, ask the user about --browser-login.

Run it with  python -E -P gemini_watch.py ...  (safe mode that still finds your
installed libraries). Do not use python -I: it hides them and the script crashes.

API key: set the GEMINI_API_KEY environment variable, or put the key alone
in the file  %USERPROFILE%\.gemini-video\key.txt
"""
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HOME = Path.home() / ".gemini-video"
KEY_FILE = HOME / "key.txt"
WORK_ROOT = HOME / "work"
MARKER = ".downloaded-by-gemini-watch.json"
# tried in this order; if all are busy, wait and go round again
CHAIN = ["gemini-3.8-flash", "gemini-4-hydrogen", "gemini-3.5-flash"]
ROUND_WAITS = [20, 40]          # seconds to wait before round 2 and round 3
RETRY_DEADLINE = 200            # stop retrying this many seconds after the first question
KEEP_DAYS = 7                   # downloads not used for this long are deleted
BIG_MB = 200                    # ask before uploading anything bigger than this
MAX_VIDEOS = 10                 # Google's limit for one request
STILL_GAP = 0.7                 # seconds before and after each key moment
BROWSERS = {"brave", "chrome", "chromium", "edge", "firefox", "opera", "safari", "vivaldi", "whale"}
MEDIA_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpg", ".mpeg", ".3gp", ".wmv",
             ".flv", ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac"}
NOT_CHECKED = ("> **Not checked:** names, specs, years, prices and quotes below come from Gemini "
               "and may be wrong. Check them before using them.")
mimetypes.add_type("video/x-flv", ".flv")  # Windows does not know this one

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
MODES = {
    "summarize": (
        "Watch and listen to the whole video. Give:\n"
        "1. One sentence saying what it is about.\n"
        "2. The main points in order, each with its timestamp (mm:ss).\n"
        "3. Anything the viewer is asked to do.\n"
        "Keep it short. Be factual. If you are unsure about something, say so."
    ),
    "research": (
        "Watch and listen to the whole video so that its content can be researched and "
        "fact-checked afterwards. Give:\n"
        "1. The topic and the speaker's main argument.\n"
        "2. Every claim, number, statistic and piece of advice, each with its timestamp (mm:ss) "
        "and the exact words used.\n"
        "3. Every name shown or spoken: people, companies, products, tools, websites, books, "
        "studies. Give the spelling seen on screen.\n"
        "4. A full transcript with timestamps.\n"
        "5. What is missing, vague or looks like advertising.\n"
        "Do not judge whether claims are true. If you are unsure about something, say so."
    ),
    "recreate": (
        "Watch and listen to the whole video so that an editor can recreate its style with "
        "different footage. Give:\n"
        "1. The format in one sentence, and how the first 3 seconds hook the viewer.\n"
        "2. A shot table: start and end time in seconds (one decimal), what is on screen, "
        "framing, camera movement, and how it cuts to the next shot.\n"
        "3. On-screen text: exact words, times, position, size compared with the frame, "
        "colour, font style and how it appears.\n"
        "4. Sound: speech transcript with timestamps, music style and tempo, sound effects, "
        "and which cuts land on the beat.\n"
        "5. Look: colours, lighting, grading and effects.\n"
        "6. Pace: number of shots, average shot length, and where the energy changes.\n"
        "7. What is needed to recreate it: footage, graphics, sound, editing steps.\n"
        "Be factual. If you are unsure about something, say so."
    ),
    "compare": (
        "Watch and listen to all the videos, then compare them. Give:\n"
        "1. One sentence on each video.\n"
        "2. A table with one column per video: topic, length, hook, structure, pace, on-screen "
        "text, sound, look, call to action.\n"
        "3. What they agree on and where they disagree, with timestamps (mm:ss).\n"
        "4. What each one does better than the others.\n"
        "Always say which video you mean by its number. Be factual. If you are unsure about "
        "something, say so."
    ),
}
FRAMES = (
    "\n\nAt the very end of your answer, write one line per video: KEY_MOMENTS, the video "
    "number, a colon, then the time in seconds (one decimal) of the single best frame for "
    "each main point in that video, comma-separated, in order. Example:\n"
    "KEY_MOMENTS 1: 2.0, 5.3\nKEY_MOMENTS 2: 1.5, 8.0"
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


def stop(code, msg):
    say(msg)
    sys.exit(code)


# ---------- links ----------

def is_url(s):
    return s.lower().startswith(("http://", "https://"))


def is_youtube(url):
    host = re.sub(r"^(www|m|music)\.", "", urlparse(url).netloc.lower())
    return host in ("youtube.com", "youtu.be")


def link_id(url):
    """Short folder name for a link, e.g. instagram-ABC123."""
    p = urlparse(url)
    host = re.sub(r"^(www|m|vm)\.", "", p.netloc.lower())
    site = re.sub(r"[^\w-]", "", host.split(".")[0]) or "link"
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
    if not vid or not re.fullmatch(r"[\w-]+", vid):
        vid = hashlib.sha1(url.encode()).hexdigest()[:10]
    return f"{site}-{vid}"


# ---------- files this script makes (downloads and 720p copies) ----------

def read_marker(folder):
    try:
        mk = json.loads((folder / MARKER).read_text(encoding="utf-8"))
        return mk if isinstance(mk, dict) else {}
    except (OSError, ValueError):
        return {}


def made_files(folder):
    """Video files in this folder that the script made itself."""
    names = {Path(str(n)).name for n in read_marker(folder).get("files", [])}
    if folder.parent == WORK_ROOT:      # also catches parts left by an interrupted run
        names |= {f.name for f in folder.glob("video.*")} | {f.name for f in folder.glob("video-720p*")}
    return [folder / n for n in sorted(names) if (folder / n).is_file()]


def touch_marker(folder, **extra):
    """Record what we made here and when it was last used."""
    mk = read_marker(folder) | extra
    mk["last_used"] = datetime.now().isoformat(timespec="seconds")
    mk["files"] = [f.name for f in made_files(folder)]
    (folder / MARKER).write_text(json.dumps(mk, indent=1), encoding="utf-8")


def remove_made(folder):
    gone = []
    for f in made_files(folder):
        f.unlink()
        gone.append(f.name)
    (folder / MARKER).unlink(missing_ok=True)
    try:
        folder.rmdir()                  # only succeeds when nothing else is inside
    except OSError:
        pass
    return gone


def shrink_folder(video):
    st = video.stat()
    tag = f"{video.resolve()}|{st.st_size}|{int(st.st_mtime)}"
    return WORK_ROOT / f"shrunk-{hashlib.sha1(tag.encode()).hexdigest()[:10]}"


def clean(src):
    p = Path(src)
    if is_url(src):
        folder = WORK_ROOT / link_id(src)
    elif p.is_file():
        folder = p.parent if read_marker(p.parent) else shrink_folder(p)
    else:
        folder = p
    if not read_marker(folder):
        say(f"Nothing to clean for {src}: this script has no downloaded files there.")
        return
    gone = remove_made(folder)
    say(f"Deleted {len(gone)} file(s) this script made in {folder}: {', '.join(gone) or 'none left'}. "
        "Notes and stills kept.")


def clean_old(in_use):
    """Delete downloads that nobody has used for KEEP_DAYS days."""
    if not WORK_ROOT.is_dir():
        return
    limit = datetime.now() - timedelta(days=KEEP_DAYS)
    for folder in WORK_ROOT.iterdir():
        mk = read_marker(folder) if folder.is_dir() and folder not in in_use else {}
        try:
            used = datetime.fromisoformat(mk.get("last_used") or mk["downloaded"])  # v4 wrote only "downloaded"
        except (KeyError, TypeError, ValueError):
            continue
        if used < limit:
            try:
                gone = remove_made(folder)
            except OSError as e:
                say(f"Could not delete an old download in {folder}: {e}")
                continue
            if gone:
                say(f"Deleted an old download (not used for {KEEP_DAYS} days): {folder.name}. "
                    "Notes and stills kept.")


def download(url, browser):
    """Download once with yt-dlp; reuse the file on later runs."""
    folder = WORK_ROOT / link_id(url)
    folder.mkdir(parents=True, exist_ok=True)

    def finished():
        return [f for f in sorted(folder.glob("video.*"))
                if re.fullmatch(r"video\.\w+", f.name) and f.suffix not in (".part", ".ytdl")]

    if read_marker(folder).get("complete") and finished():
        touch_marker(folder)
        say(f"Reusing earlier download: {finished()[0]}")
        return finished()[0]
    touch_marker(folder)                # first, so an interrupted download is still cleaned up
    say(f"Downloading {url} ...")
    cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "-f", "bv*+ba/b",
           "--merge-output-format", "mp4", "-o", str(folder / "video.%(ext)s")]
    if browser:
        say(f"Using the sign-in from {browser} for this one download.")
        cmd += ["--cookies-from-browser", browser]
    r = subprocess.run(cmd + ["--", url], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not finished():
        remove_made(folder)
        out = (r.stderr or r.stdout or "").strip()
        tail = "\n".join(out.splitlines()[-3:])
        if browser and re.search(r"(?i)cookie|decrypt|DPAPI", out):
            stop(4, f"LOGIN FAILED: could not read the {browser} sign-in. On Windows, Chrome and Edge "
                    f"usually block this; Firefox works. Or save the video and give me the file.\n{tail}")
        if re.search(r"(?i)log ?in|sign ?in|cookies|private|empty media response", out):
            stop(4, f"LOGIN NEEDED: this link cannot be opened without signing in.\n{tail}")
        sys.exit(f"Could not download this link.\n{tail}")
    touch_marker(folder, complete=True)
    say(f"Saved video to {finished()[0]}")
    return finished()[0]


# ---------- video size ----------

def probe(video):
    """(width, height, seconds); zeros when unknown or audio only."""
    fp = shutil.which("ffprobe")
    if not fp:
        return 0, 0, 0.0
    r = subprocess.run([fp, "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", str(video)], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return 0, 0, 0.0
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    try:
        secs = float(d.get("format", {}).get("duration", 0))
    except ValueError:
        secs = 0.0
    return v.get("width", 0), v.get("height", 0), secs


def megabytes(video):
    return video.stat().st_size / 1_000_000


def shrink(video):
    """A 720p copy for uploading. The original is never changed."""
    ff = shutil.which("ffmpeg")
    if not ff:
        sys.exit("ffmpeg is needed for --shrink and was not found.")
    if not probe(video)[0]:
        say(f"{video.name} has no picture to shrink, so it will be uploaded as it is.")
        return video
    folder = video.parent if video.parent.parent == WORK_ROOT else shrink_folder(video)
    folder.mkdir(parents=True, exist_ok=True)
    small = folder / "video-720p.mp4"
    if not small.exists():
        touch_marker(folder)
        say(f"Shrinking {video.name} ({megabytes(video):.0f} MB) to 720p ...")
        part = folder / "video-720p.part.mp4"
        r = subprocess.run([ff, "-v", "error", "-y", "-i", str(video), "-vf",
                            "scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)'",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "128k", str(part)], capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            part.unlink(missing_ok=True)
            sys.exit("Could not shrink the video, so nothing was uploaded.\n" + r.stderr.strip()[-300:])
        part.replace(small)
    touch_marker(folder)
    if small.stat().st_size >= video.stat().st_size:
        say("The 720p copy is not smaller, so the original will be uploaded.")
        return video
    say(f"720p copy: {megabytes(small):.0f} MB (original {megabytes(video):.0f} MB, unchanged).")
    return small


# ---------- notes and stills ----------

def next_notes_path(folder, stem):
    n = 1
    while (folder / f"{stem}.gemini-{n:02d}.md").exists():
        n += 1
    return folder / f"{stem}.gemini-{n:02d}.md"


def key_moments(text, number, total):
    """Times in seconds that Gemini gave for one video."""
    found = re.findall(r"KEY_MOMENTS[ _]*(\d*)\W*?:([^\n]+)", text)
    lines = [t for n, t in found if n == str(number) or (total == 1 and not n)]
    times = []
    for tok in re.findall(r"\d+(?::\d+)*(?:\.\d+)?", lines[-1] if lines else ""):
        secs = 0.0
        for part in tok.split(":"):
            secs = secs * 60 + float(part)
        if secs not in times:
            times.append(secs)
    return times


def grab_frames(video, times, out):
    """3 stills around each moment, plus a contact sheet with one row per moment."""
    ff = shutil.which("ffmpeg")
    if not ff:
        say("ffmpeg not found, so no stills were taken.")
        return
    length = probe(video)[2]
    if length:
        late = [t for t in times if t > length]
        if late:
            say(f"Skipped times past the end of the video: {late}")
        times = [t for t in times if t <= length]
    if not times:
        say(f"No usable key moments for {video.name}, so no stills were taken.")
        return
    out.mkdir(parents=True, exist_ok=True)
    rows, count = [], 0
    for i, t in enumerate(times, 1):
        row = []
        for tag, shift in (("a-before", -STILL_GAP), ("b-at", 0), ("c-after", STILL_GAP)):
            at = max(0.0, t + shift)
            if length:
                at = min(at, max(0.0, length - 0.1))
            f = out / f"{i:02d}{tag}_{at:.1f}s.jpg"
            subprocess.run([ff, "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", str(video),
                            "-frames:v", "1", "-vf", "scale=540:-2", str(f)])
            if f.exists():
                row.append(f)
        count += len(row)
        if len(row) == 3:
            rows.append(row)
    # at most 4 moments per sheet, so each picture stays big enough to judge
    sheets = [rows[i:i + 4] for i in range(0, len(rows), 4)]
    for s, part in enumerate(sheets, 1):
        files = [f for row in part for f in row]
        cmd = [ff, "-v", "error", "-y"]
        for f in files:
            cmd += ["-i", str(f)]
        name = "contact-sheet.jpg" if len(sheets) == 1 else f"contact-sheet-{s}.jpg"
        grid = f"concat=n={len(files)},scale=270:-2,tile=3x{len(part)}"
        subprocess.run(cmd + ["-filter_complex", grid, "-frames:v", "1", str(out / name)])
    say(f"Saved {count} stills for {len(times)} moments to {out}")


# ---------- Gemini ----------

def answer_text(resp):
    """The answer only, without Gemini's hidden 'thought' parts."""
    try:
        parts = resp.candidates[0].content.parts or []
        text = "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))
    except Exception:
        text = ""
    return (text or resp.text or "(no answer returned)").strip()


def ask(client, contents, first):
    from google.genai import errors
    chain = [first] + [m for m in CHAIN if m != first] if first else list(CHAIN)
    dead, quota = set(), set()
    start = time.time()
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
                resp = client.models.generate_content(model=m, contents=contents)
                return answer_text(resp), m
            except (errors.ServerError, errors.ClientError) as e:
                code = getattr(e, "code", None)
                if code == 404:
                    dead.add(m)
                    say(f"  {m} not found (404), skipping it.")
                elif code == 429:
                    quota.add(m)
                    say(f"  {m} limit reached (429), skipping it.")
                elif isinstance(e, errors.ServerError):
                    say(f"  {m} busy ({code}).")
                else:
                    raise
        if all(m in dead or m in quota for m in chain):
            break
    if quota:
        sys.exit("Gemini usage limit reached on the available models. Try again later "
                 "or check the key's quota at https://aistudio.google.com/")
    sys.exit("All Gemini models are busy right now. Try again in a few minutes.")


def build_prompt(mode, questions, total, frames):
    if not mode and not questions:
        mode = "compare" if total > 1 else None
    parts = [MODES[mode]] if mode else ([] if questions else [DEFAULT_PROMPT])
    if len(questions) == 1:
        parts.append(("Also answer this: " if mode else "") + questions[0])
    elif questions:
        parts.append(("Also answer" if mode else "Answer") + " each of these questions separately, "
                     "under its own numbered heading that repeats the question:\n"
                     + "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1)))
    if frames:
        parts[-1] += FRAMES
    return "\n\n".join(parts)


def split_args(args):
    """Positional arguments are sources (links, files) or questions."""
    sources, questions = [], []
    for i, a in enumerate(args):
        if a.startswith("--"):
            sys.exit(f"Unknown option: {a}")
        looks_like_file = Path(a).suffix.lower() in MEDIA_EXT and "\n" not in a
        if is_url(a) or Path(a).is_file():
            kind = sources
        elif i == 0 or looks_like_file:
            sys.exit(f"File not found: {a}")
        else:
            kind = questions
        if a not in kind:
            kind.append(a)
    return sources, questions


def main():
    # show every symbol (arrows, emoji, Arabic) on Windows instead of crashing
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = sys.argv[1:]

    def take(flag):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                sys.exit(f"{flag} needs a value")
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return None

    def has(name):
        if name in args:
            args.remove(name)
            return True
        return False

    model, chosen_dir, to_clean = take("--model"), take("--dir"), take("--clean")
    mode, browser = take("--mode"), take("--browser-login")
    frames, save, want_small, full = has("--frames"), not has("--no-save"), has("--shrink"), has("--full-size")
    has("--pro")  # old option, kept so old commands still run

    if to_clean:
        for src in [to_clean] + args:
            clean(src)
        return
    if mode and mode not in MODES:
        sys.exit(f"--mode must be one of: {', '.join(MODES)}")
    if browser and browser.lower() not in BROWSERS:
        sys.exit(f"--browser-login must be one of: {', '.join(sorted(BROWSERS))}")

    from google import genai
    from google.genai import types
    if has("--list-models"):
        for m in genai.Client(api_key=get_key()).models.list():
            if "generateContent" in (m.supported_actions or []):
                print(m.name)
        return
    if not args:
        sys.exit(__doc__)

    sources, questions = split_args(args)
    total = len(sources)
    if total > MAX_VIDEOS:
        sys.exit(f"Gemini takes at most {MAX_VIDEOS} videos at once; you gave {total}.")
    if mode == "compare" and total < 2:
        sys.exit("--mode compare needs at least 2 videos.")
    prompt = build_prompt(mode, questions, total, frames)
    key = get_key()

    clean_old({WORK_ROOT / link_id(s) for s in sources if is_url(s)}
              | {d for s in sources if not is_url(s) for d in (Path(s).resolve().parent, shrink_folder(Path(s)))})

    # 1. get every video onto this laptop (YouTube is read by Gemini directly, unless stills are wanted)
    videos = {}
    for s in sources:
        if not is_url(s):
            videos[s] = Path(s)
        elif frames or not is_youtube(s):
            videos[s] = download(s, browser.lower() if browser else None)

    # 2. stop before any upload if a video is big and the user has not decided yet
    upload = dict(videos)
    big = [s for s, v in videos.items() if megabytes(v) > BIG_MB]
    if big and want_small:
        for s in big:
            upload[s] = shrink(videos[s])
    elif big and not full:
        lines = []
        for s in big:
            w, h, secs = probe(videos[s])
            lines.append(f"  - {videos[s].name if not is_url(s) else s}: {megabytes(videos[s]):.0f} MB, "
                         f"{w}x{h}, {int(secs // 60)} min {int(secs % 60)} s")
        stop(3, "BIG VIDEO, nothing uploaded yet. Ask the user, then run again with --shrink (720p copy, "
                "original unchanged) or --full-size:\n" + "\n".join(lines))

    # 3. upload and ask; whatever happens, delete every upload from Google
    client = genai.Client(api_key=key)
    uploaded = []
    try:
        contents = []
        for i, s in enumerate(sources, 1):
            if total > 1:
                contents.append(f"Video {i}: {link_id(s) if is_url(s) else Path(s).name}")
            if s not in upload:
                contents.append(types.Part(file_data=types.FileData(file_uri=s)))
                continue
            say(f"Uploading {upload[s].name} ({megabytes(upload[s]):.0f} MB) ...")
            with open(upload[s], "rb") as fh:  # a path would crash on Arabic or emoji file names
                f = client.files.upload(file=fh, config={"mime_type": mimetypes.guess_type(upload[s].name)[0]})
            uploaded.append(f.name)
            while f.state and f.state.name == "PROCESSING":
                time.sleep(3)
                f = client.files.get(name=f.name)
            if f.state and f.state.name == "FAILED":
                sys.exit(f"Gemini could not process {upload[s].name}.")
            contents.append(f)
        text, used = ask(client, contents + [prompt], model)
    finally:
        for name in uploaded:
            try:
                client.files.delete(name=name)
            except Exception:
                say(f"Could not delete the uploaded copy {name}; Google removes it by itself after 48 hours.")

    # 4. save first, and show the answer even if saving fails
    try:
        if save:
            names = [link_id(s) if is_url(s) else Path(s).stem for s in sources]
            if total == 1:
                stem = names[0]
            else:
                tag = hashlib.sha1("|".join(sources).encode()).hexdigest()[:6]
                stem = f"compare-{'-vs-'.join(names)[:60]}-{tag}"
            if chosen_dir:
                folder = Path(chosen_dir)
            elif is_url(sources[0]):
                folder = WORK_ROOT / stem
            else:
                folder = Path(sources[0]).resolve().parent
            folder.mkdir(parents=True, exist_ok=True)
            out = next_notes_path(folder, stem)
            listed = sources[0] if total == 1 else "".join(f"\n- Video {i}: {s}" for i, s in enumerate(sources, 1))
            out.write_text(f"# Gemini notes: {stem}\n\n{NOT_CHECKED}\n\nSource: {listed}\n\nModel: {used}\n"
                           f"Date: {datetime.now():%Y-%m-%d %H:%M}\n\nQuestion: {prompt}\n\n---\n\n{text}\n",
                           encoding="utf-8")
            say(f"\nSaved to {out}")
            if frames:
                for i, s in enumerate(sources, 1):
                    where = out.with_name(out.stem + "-frames")
                    grab_frames(videos[s], key_moments(text, i, total),
                                where / f"video-{i}_{names[i - 1]}" if total > 1 else where)
    finally:
        print(text)


if __name__ == "__main__":
    main()
