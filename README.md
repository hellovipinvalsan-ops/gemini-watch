# gemini-watch: a Claude Code skill

Claude can't watch video or hear audio. This skill sends a video, audio file or YouTube link to Google Gemini and brings back text notes: a summary, a timestamped shot list, a transcript, on-screen text and possible mistakes.

## Setup (about 10 minutes)

1. **Python library:** run `pip install google-genai`.
2. **Gemini API key:** get a free key at https://aistudio.google.com/apikey. Save the key alone in a text file:
   - Windows: `%USERPROFILE%\.gemini-video\key.txt`
   - Mac/Linux: `~/.gemini-video/key.txt`

   You can also set the `GEMINI_API_KEY` environment variable instead. Never share the key or commit it to GitHub.
3. **Install the skill:** copy this whole `gemini-watch` folder into `~/.claude/skills/` (Windows: `%USERPROFILE%\.claude\skills\`).
4. Restart Claude Code. Then ask: "Watch this video: C:\path\to\video.mp4".

## Use it without Claude

```
python scripts/gemini_watch.py "video.mp4" "List every cut with timestamps"
python scripts/gemini_watch.py --list-models
```

## Good to know

- Your file is uploaded to Google's servers and deleted once the answer comes back. On the free tier, Google may use uploads to improve its products, so don't send private footage.
- The default model is `gemini-4-hydrogen`. If it's busy, the script tries a list of backup models. Pick one yourself with `--model NAME`.
- Don't trust Gemini's names and specs blindly. Check important facts yourself.
