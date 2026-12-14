r"""
gemini_watch.py - let Claude "watch" and "listen" through Google Gemini.

Sends a video or audio file (or a YouTube link) to Gemini with a question,
prints Gemini's answer, and saves it as a .md file next to the video.
The uploaded copy is deleted from Google's servers when done.

Usage:
  python gemini_watch.py "C:\path\video.mp4"
  python gemini_watch.py "C:\path\video.mp4" "List every cut with timestamps"
  python gemini_watch.py "https://www.youtube.com/watch?v=..." "Summarise this"
  python gemini_watch.py --list-models
Options:
  --model NAME   pick a Gemini model (default: gemini-4-hydrogen)
  --pro          use the stronger model (gemini-4-hydrogen)
  --no-save      do not write the .md file

API key: set the GEMINI_API_KEY environment variable, or put the key alone
in the file  %USERPROFILE%\.gemini-video\key.txt
"""
import os
import sys
import time
from pathlib import Path

from google import genai
from google.genai import errors, types

KEY_FILE = Path.home() / ".gemini-video" / "key.txt"
DEFAULT_MODEL = "gemini-4-hydrogen"
PRO_MODEL = "gemini-4-hydrogen"
# tried in order if the chosen model is busy or missing
FALLBACKS = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-pro", "gemini-2.5-flash"]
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


def get_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key and KEY_FILE.exists():
        key = KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit(f"No Gemini API key found. Set GEMINI_API_KEY or create {KEY_FILE}")
    return key


def main():
    args = sys.argv[1:]
    model, save = DEFAULT_MODEL, True
    if "--list-models" in args:
        client = genai.Client(api_key=get_key())
        for m in client.models.list():
            if "generateContent" in (m.supported_actions or []):
                print(m.name)
        return
    if "--pro" in args:
        args.remove("--pro")
        model = PRO_MODEL
    if "--model" in args:
        i = args.index("--model")
        model = args[i + 1]
        del args[i:i + 2]
    if "--no-save" in args:
        args.remove("--no-save")
        save = False
    if not args:
        sys.exit(__doc__)

    source = args[0]
    prompt = args[1] if len(args) > 1 else DEFAULT_PROMPT
    client = genai.Client(api_key=get_key())
    uploaded = None

    if source.startswith("http"):
        media = types.Part(file_data=types.FileData(file_uri=source))
    else:
        path = Path(source)
        if not path.exists():
            sys.exit(f"File not found: {path}")
        print(f"Uploading {path.name} ...", file=sys.stderr)
        uploaded = client.files.upload(file=str(path))
        while uploaded.state and uploaded.state.name == "PROCESSING":
            time.sleep(3)
            uploaded = client.files.get(name=uploaded.name)
        if uploaded.state and uploaded.state.name == "FAILED":
            sys.exit("Gemini could not process this file.")
        media = uploaded

    chain = [model] + [m for m in FALLBACKS if m != model]
    try:
        text = None
        for m in chain:
            try:
                print(f"Asking {m} ...", file=sys.stderr)
                resp = client.models.generate_content(model=m, contents=[media, prompt])
                text, model = resp.text or "(no answer returned)", m
                break
            except (errors.ServerError, errors.ClientError) as e:
                if getattr(e, "code", None) not in (429, 500, 503, 404):
                    raise
                print(f"  {m} unavailable ({e.code}), trying next ...", file=sys.stderr)
        if text is None:
            sys.exit("All Gemini models are busy right now. Try again in a few minutes.")
    finally:
        if uploaded is not None:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                pass

    print(text)
    if save and not source.startswith("http"):
        out = Path(source).with_suffix(".gemini.md")
        out.write_text(f"# Gemini notes: {Path(source).name}\n\nModel: {model}\n\n"
                       f"Question: {prompt}\n\n---\n\n{text}\n", encoding="utf-8")
        print(f"\nSaved to {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
