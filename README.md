# gemini-watch: a Claude Code skill

Claude can't watch video or hear audio. This skill sends a video, an audio file, a YouTube link or an Instagram/TikTok reel link to Google Gemini. It brings back text notes: a summary, a timestamped shot list, a transcript, on-screen text and possible mistakes. It can also save stills of the key moments.

## Setup (about 10 minutes)

1. **Python 3.11 or newer**, then run `pip install google-genai yt-dlp`.
   - `yt-dlp` downloads Instagram, TikTok and other reel links.
   - Optional: install **ffmpeg** (https://ffmpeg.org/download.html) for the `--frames` stills.
2. **Gemini API key:** get a free key at https://aistudio.google.com/apikey. Save the key alone in a text file:
   - Windows: `%USERPROFILE%\.gemini-video\key.txt`
   - Mac/Linux: `~/.gemini-video/key.txt`

   You can also set the `GEMINI_API_KEY` environment variable instead. Never share the key or commit it to GitHub.
3. **Install the skill:** copy this whole `gemini-watch` folder into `~/.claude/skills/` (Windows: `%USERPROFILE%\.claude\skills\`).
4. Restart Claude Code. Then ask: "Watch this reel: https://www.instagram.com/reel/..." or "Watch C:\path\to\video.mp4".

## Use it without Claude

```
python -E -P scripts/gemini_watch.py "video.mp4" "List every cut with timestamps"
python -E -P scripts/gemini_watch.py "https://www.instagram.com/reel/ABC123/" --frames
python -E -P scripts/gemini_watch.py --clean "https://www.instagram.com/reel/ABC123/"
python -E -P scripts/gemini_watch.py --list-models
```

| Option | What it does |
|---|---|
| `--frames` | Saves a still at each key moment, plus one contact sheet (needs ffmpeg). |
| `--dir FOLDER` | Where to keep a link's download, notes and stills. The default is `~/.gemini-video/work/<site>-<id>`. |
| `--clean LINK` | Deletes the video the script downloaded for that link. Notes and stills are kept. |
| `--model NAME` | Tries this model first. |
| `--no-save` | Doesn't write a notes file. |

## How it works

- **Links are downloaded once and reused**, so you can ask many questions about the same video. Run `--clean` when you're done. It only ever deletes files the script downloaded itself.
- **Every answer is saved as a new numbered file** (`.gemini-01.md`, `-02.md` and so on), so nothing is overwritten. The answer is saved before it's shown, so a display problem can't lose it.
- **Models:** it tries `gemini-3.8-flash` first, then `gemini-4-hydrogen`, then `gemini-3.5-flash`. If all are busy, it waits and tries again. Run `--list-models` to see what your key can use.
- **Run it with `python -E -P`**. This safe mode still finds your installed libraries. Don't use `python -I`: it can hide the Gemini library and the script crashes.

## Good to know

- Your file is uploaded to Google's servers and deleted once the answer comes back. On the free tier, Google may use uploads to improve its products, so don't send private footage.
- Gemini's timings can be about 1 second off, so check the stills.
- Don't trust Gemini's names and specs blindly. Check important facts yourself.
- Only download videos you're allowed to use, and respect each platform's terms.
