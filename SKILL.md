---
name: gemini-watch
description: Watch and listen to a video, audio file or YouTube link through Google Gemini, because Claude cannot play video or hear sound itself. Use whenever the user shares or names a video/audio file or YouTube URL and wants it checked, described, summarised, transcribed, timed, or reviewed for mistakes (music, speech, cuts, captions, sync).
---

# Gemini watch

Claude cannot view moving video or hear audio. This skill sends the file to Gemini and returns text notes.

## Run it

On Mac or Linux, use `~/.claude/skills/gemini-watch/scripts/gemini_watch.py` and `~/.gemini-video/key.txt`.

```
python "%USERPROFILE%\.claude\skills\gemini-watch\scripts\gemini_watch.py" "<file path or YouTube URL>" ["question"]
```

- With no question it gives a summary, a timestamped shot timeline with on-screen text, the audio (speech, music, effects, quality) and possible mistakes.
- Add a specific question for focused work, for example "List every cut with timestamps" or "Is the music in sync with the cuts?".
- It saves `<video>.gemini.md` next to a local file and deletes the uploaded copy from Google.
- `--model NAME` picks a model. `--list-models` shows the models the key can use. The script sets the default model. If a model is busy (503/429), the script moves down a backup list by itself.
- Run it with a timeout of about 5 minutes. Large files take longer to upload.

## Rules

- The API key lives in `%USERPROFILE%\.gemini-video\key.txt`. Never read it out, print it, or ask the user to paste it into chat. If it is missing, tell the user to paste the key into that file with Notepad.
- Do not trust Gemini's names, specs, years or history for products, people or places. Check them with the user first. Gemini sometimes "corrects" a correct name to a wrong one.
- Uploads go to Google's servers. On the free tier, Google may use them. Before sending client material, number plates, faces or private footage, check that the user is fine with that.
- For cheap local checks, ffmpeg frames (Claude looks at stills) plus faster-whisper (speech to text) still work without Gemini.
