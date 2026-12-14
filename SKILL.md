---
name: gemini-watch
description: Watch and listen to a video, audio file, YouTube link or Instagram/TikTok reel link through Google Gemini, because Claude cannot play video or hear sound itself. Use whenever the user shares or names a video/audio file or video link and wants it checked, described, summarised, transcribed, timed, or reviewed for mistakes (music, speech, cuts, captions, sync).
---

# Gemini watch (v4, 15 Dec 2026)

Claude cannot view moving video or hear audio. This skill sends the file to Gemini and returns text notes.

## Before you run it

Ask the user one question first: "Do you want screenshots of the key moments?" If yes, add `--frames`.

## Run it

On Mac or Linux, use `python3 -E -P ~/.claude/skills/gemini-watch/scripts/gemini_watch.py`, and the key and work folders are under `~/.gemini-video/`.

```
python -E -P "%USERPROFILE%\.claude\skills\gemini-watch\scripts\gemini_watch.py" "<file path or link>" ["question"] [--frames] [--dir FOLDER]
```

- **Sources:** a local file, a YouTube link (Gemini reads it directly), or an Instagram, TikTok or other video link (the script downloads it with yt-dlp first).
- **Download, watch, work, delete:** a link is downloaded once into its work folder and reused on every later run, so you can ask many questions about the same video. When the user's task on that video is finished, run `--clean "<same link>"` (add the same `--dir` if you used one) and tell the user in one line. Clean deletes only the video files the script downloaded. It never deletes notes, stills or the user's own files.
- **Work folder:** `%USERPROFILE%\.gemini-video\work\<site>-<id>` by default. When the work belongs to a project, pass `--dir` with a project folder (for example a `video` folder inside the project).
- **Notes:** every answer is saved as a new numbered file, `<name>.gemini-01.md`, `-02.md` and so on. Earlier answers are never overwritten. YouTube answers are saved too.
- **Screenshots (`--frames`):** Gemini ends its answer with a `KEY_MOMENTS:` line. The script saves a still at each time, plus `contact-sheet.jpg`, in `<name>.gemini-NN-frames`. Gemini's times can be about 1 s off: look at every still yourself and take a better one with ffmpeg if it misses the point.
- **No question:** it gives a summary, a timestamped shot timeline with on-screen text, the audio (speech, music, effects, quality) and possible mistakes.
- **Models:** it tries gemini-3.8-flash first (the default), then gemini-4-hydrogen, then gemini-3.5-flash. If all are busy, it waits 20 s and tries again, then 40 s. `--model NAME` puts a model first. `--list-models` shows the models the key can use.
- Run it with a timeout of about 5 minutes. Large files take longer to upload.
- **Python mode:** always run it as `python -E -P` (a safe mode that still finds the installed Gemini library). Never use `python -I`: it hides the library and the script crashes with "No module named 'typing_extensions'".
- **Answers are saved before they are shown**, and the script shows every symbol (arrows, emoji, Arabic), so no extra encoding setting is needed.

## Rules

- The API key lives in `%USERPROFILE%\.gemini-video\key.txt`. Never read it out, print it, or ask the user to paste it into chat. If it is missing, tell the user to paste the key into that file with Notepad.
- Do not trust Gemini's names, specs, years or history for products, people or places. Check them with the user first. Gemini sometimes "corrects" a correct name to a wrong one.
- Uploads go to Google's servers. On the free tier, Google may use them. Before sending client material, number plates, faces or private footage, check that the user is fine with that.
- For cheap local checks, ffmpeg frames (Claude looks at stills) plus faster-whisper (speech to text) still work without Gemini.
