---
name: gemini-watch
description: Watch and listen to a video, audio file, YouTube link or Instagram/TikTok reel link through Google Gemini, because Claude cannot play video or hear sound itself. Use whenever the user shares or names a video/audio file or video link and wants it checked, described, summarised, researched, compared, recreated, transcribed, timed, or reviewed for mistakes (music, speech, cuts, captions, sync).
---

# Gemini watch (v6, 19 Dec 2026)

Claude cannot view moving video or hear audio. This skill sends one or more videos to Gemini and returns text notes.

## Step 1: ask what to do

Use the `AskUserQuestion` tool, so the user gets tabs to click. Ask: **"What to do with this video?"** (several links: "these videos").

| Tab | Show it | Script option | What to do with the answer |
|---|---|---|---|
| Summarize | always | `--mode summarize` | Give the main points. |
| Research | always | `--mode research` | Check the claims, names and tools in the video on the web, with a source link for each. Say what is true, false or unproven. |
| Analyse for recreation | always | `--mode recreate` | Give a shot-by-shot plan to recreate the style with the user's own footage. |
| Compare | only with 2 or more videos | `--mode compare` | Give the differences and what each video does better. |

The tool adds "Other" by itself. Do not add an "Others" tab. If the user picks it, put their words in as the question and leave `--mode` out.

Skip this question when the user's message already says what they want. If you cannot ask (a subagent or a scheduled run), use Summarize.

## Step 2: ask only after Research or Analyse for recreation

In one more `AskUserQuestion` call, ask both:
1. "Do you want screenshots of the key moments?" Yes or No. If yes, add `--frames`.
2. "Is this personal or business?" Personal or Business. Keep the answer to that purpose. Never add a business angle to a personal video.

Do not ask these for Summarize, Compare or Other.

## Step 3: run it

On Mac or Linux, use `python3 -E -P ~/.claude/skills/gemini-watch/scripts/gemini_watch.py`, and the key and work folders are under `~/.gemini-video/`.

```
python -E -P "%USERPROFILE%\.claude\skills\gemini-watch\scripts\gemini_watch.py" "<link or file>" ["<link or file>" ...] ["question" ...] [--mode NAME] [--frames] [--dir FOLDER]
```

- **Sources:** local files, YouTube links (Gemini reads them directly), and Instagram, TikTok or other links (downloaded with yt-dlp first). Up to 10 videos in one run, Google's limit (https://ai.google.dev/gemini-api/docs/video-understanding).
- **Several questions:** put them all in one run, each in its own quotes. The video is uploaded once and every question is answered under its own heading. Do not run the script once per question.
- **No mode and no question:** one video gets a full description (summary, shot timeline, audio, possible mistakes). Several videos get a comparison.
- **Time:** use a 5-minute timeout for one short video. For several videos, a big video or `--shrink`, run it in the background.
- **Notes:** every answer is a new numbered file, `<name>.gemini-01.md`, `-02.md` and so on, saved before it is shown. Each starts with a "Not checked" line. Pass `--dir` with a project folder when the work belongs to a project (for example a `video` folder inside the project).
- **Models:** gemini-3.8-flash first, then gemini-4-hydrogen, then gemini-3.5-flash. If all are busy, it waits 20 s, then 40 s. `--model NAME` puts a model first. `--list-models` shows what the key can use.
- **Python mode:** always `python -E -P`. Never `python -I`: it hides the Gemini library and the script crashes.

## Step 4: check the stills (`--frames`)

The script saves 3 stills per key moment: `a-before`, `b-at` and `c-after`, 0.7 s apart. The contact sheet has one row per moment. Look at the sheet, pick the clearest still in each row, and show the user only those. If none of the 3 shows the point, take a better one with ffmpeg.

## When the script stops and needs the user's OK

- **"BIG VIDEO" (exit code 3):** the video is over 200 MB and nothing was uploaded. Tell the user the size and length, and ask: shrink to 720p for a faster upload, or upload at full size? Then run the same command again with `--shrink` or `--full-size`. Shrinking makes a copy; the original is never changed. Never add either option before the user answers.
- **"LOGIN NEEDED" (exit code 4):** ask the user for an OK **each time**, even if they agreed before. Say plainly: "I would let the download tool read your browser's saved sign-ins for this one download." Only after a clear yes, run again with `--browser-login firefox` (or the browser they name).
  - On Windows, Chrome and Edge usually block this (https://github.com/yt-dlp/yt-dlp/issues/10927). Firefox works. Never suggest weakening the browser's protection or exporting cookies.
  - If it is blocked, ask the user to save the video and share the file.

## Step 5: clean up

- Downloads stay in `%USERPROFILE%\.gemini-video\work` and are reused on later runs. When the user's task is finished, run `--clean "<link>"` (several links are fine) and say so in one line.
- If that is forgotten, the next run deletes any download not used for 7 days.
- Cleaning deletes only video files the script made. It never deletes notes, stills or the user's own files.

## Rules

- The API key lives in `%USERPROFILE%\.gemini-video\key.txt`. Never read it out, print it, or ask the user to paste it into chat. If it is missing, tell the user to paste the key into that file with Notepad.
- Do not trust Gemini's names, specs, years or history for products, people or places. In your reply, mark each one "not checked" until a source or the user confirms it. Gemini sometimes "corrects" a correct name to a wrong one.
- Uploads go to Google's servers. On the free tier, Google may use them. Before sending client material, number plates, faces or private footage, check that the user is fine with that.
- For cheap local checks, ffmpeg frames (Claude looks at stills) plus faster-whisper (speech to text) still work without Gemini.
