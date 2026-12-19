# gemini-watch: a Claude Code skill

Claude can't watch video or hear audio. This skill sends a video, an audio file, a YouTube link or an Instagram/TikTok reel link to Google Gemini. It brings back text notes: a summary, points to research, a shot-by-shot plan to recreate the style, or a comparison of several videos. It can also save stills of the key moments.

## Setup (about 10 minutes)

1. **Python 3.11 or newer**, then run `pip install google-genai yt-dlp`.
   - `yt-dlp` downloads Instagram, TikTok and other reel links.
   - Optional: install **ffmpeg** (https://ffmpeg.org/download.html) for the `--frames` stills and for `--shrink`.
2. **Gemini API key:** get a free key at https://aistudio.google.com/apikey. Save the key alone in a text file:
   - Windows: `%USERPROFILE%\.gemini-video\key.txt`
   - Mac/Linux: `~/.gemini-video/key.txt`

   You can also set the `GEMINI_API_KEY` environment variable instead. Never share the key or commit it to GitHub.
3. **Install the skill:** copy this whole `gemini-watch` folder into `~/.claude/skills/` (Windows: `%USERPROFILE%\.claude\skills\`).
4. Restart Claude Code. Then ask: "Watch this reel: https://www.instagram.com/reel/..." or "Watch C:\path\to\video.mp4". Claude asks what to do with the video: Summarize, Research, Analyse for recreation, or Compare when you share several.

## Use it without Claude

```
python -E -P scripts/gemini_watch.py "video.mp4" "List every cut with timestamps"
python -E -P scripts/gemini_watch.py "https://www.instagram.com/reel/ABC123/" --mode recreate --frames
python -E -P scripts/gemini_watch.py LINK1 LINK2 --mode compare
python -E -P scripts/gemini_watch.py LINK "What song is it?" "Who is speaking?"
python -E -P scripts/gemini_watch.py --clean "https://www.instagram.com/reel/ABC123/"
python -E -P scripts/gemini_watch.py --list-models
```

| Option | What it does |
|---|---|
| `--mode NAME` | A ready-made job: `summarize`, `research`, `recreate` or `compare` (2 or more videos). Your own questions are added to it. |
| `--frames` | Saves 3 stills around each key moment, plus a contact sheet (needs ffmpeg). |
| `--dir FOLDER` | Where to keep the notes and stills. Downloaded videos always stay in `~/.gemini-video/work`. |
| `--shrink` | Uploads a 720p copy of a video over 200 MB. The original isn't changed (needs ffmpeg). |
| `--full-size` | Uploads a video over 200 MB as it is. |
| `--browser-login NAME` | For login-only links: lets yt-dlp read the sign-in saved in that browser, such as `firefox`. |
| `--clean LINK` | Deletes the video files the script made for that link. Notes and stills are kept. |
| `--model NAME` | Tries this model first. |
| `--no-save` | Doesn't write a notes file. |

## How it works

- **Links are downloaded once and reused**, so you can ask many questions about the same video. Run `--clean` when you're done. Downloads not used for 7 days are deleted on the next run. The script only ever deletes video files it made itself.
- **Several at once:** up to 10 videos and several questions in one run.
- **Big videos stop first:** nothing over 200 MB is uploaded until you choose `--shrink` or `--full-size`.
- **Every answer is saved as a new numbered file** (`.gemini-01.md`, `-02.md` and so on), so nothing is overwritten. It's saved before it's shown, and it's still shown if saving fails.
- **Models:** it tries `gemini-3.8-flash` first, then `gemini-4-hydrogen`, then `gemini-3.5-flash`. If all are busy, it waits and tries again. Run `--list-models` to see what your key can use.
- **Run it with `python -E -P`**. This safe mode still finds your installed libraries. Don't use `python -I`: it can hide the Gemini library and the script crashes.

## Good to know

- Your file is uploaded to Google's servers and deleted once the answer comes back. On the free tier, Google may use uploads to improve its products, so don't send private footage.
- Gemini's timings can be about 1 second off, so check the stills.
- Don't trust Gemini's names and specs blindly. Check important facts yourself.
- `--browser-login` gives yt-dlp access to your browser's saved sign-ins, so use it only when you need it. On Windows, Chrome and Edge usually block it (https://github.com/yt-dlp/yt-dlp/issues/10927). It hasn't been tested with a real sign-in.
- Only download videos you're allowed to use, and respect each platform's terms.

## What's new

**v6 (19 Dec 2026)**
- Files with Arabic, emoji or other non-English names no longer crash the upload. Neither do `.flv` files.
- Time-outs at Google (error 504) move on to the next model, and busy models are tried again after a slow upload.

**v5 (19 Dec 2026)**
- Ready-made jobs (`--mode`), several videos and questions in one run, and 3 stills per key moment.
- A stop before big uploads, an option for login-only links, and automatic deletion of old downloads.
