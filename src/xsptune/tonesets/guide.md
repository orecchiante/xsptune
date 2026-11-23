# Making a sound set for XSPtune

This guide is for you and for an AI agent working for you (Codex, Claude Code…). Print it any time with
`xsptune sets guide`. In XSPtune, Tones → Sets ▾ → Create with AI… copies ready-made instructions that point
here, with the full path of the `xsptune` command on this computer.

A **sound set** replaces the speaker's prompt tones. The speaker has a fixed amount of space for each tone, so
every file must match it exactly; `xsptune sets design` and `xsptune sets convert` do that. They need `lame`
and `ffmpeg` (macOS: `brew install lame ffmpeg`); importing and using sets does not.

## Where sets go

Both commands write the set to the **sets folder**:

    {SETS_FOLDER}

XSPtune watches it: when a new or changed set appears there, Tones shows it with a button to import it. You
never have to look for files. (`xsptune sets folder` prints the path; `--out` writes somewhere else, and then
you drag that folder onto Tones or run `xsptune sets import FOLDER`.)

If an agent's sandbox cannot write to the sets folder, it should ask for permission to write there, or write
the set inside its workspace with `--out` and tell you the full path to drag onto Tones.

Each set folder holds `set.json`, one MP3 per tone and a `preview/` folder with WAVs filtered to sound like the
speaker (`preview/all.wav` plays every tone). In the app you can also listen with ▶ before importing.

## Two ways to make a set

**Create new sounds** from a description ("calm wooden chimes", "retro 8-bit"): write a *recipe* (instruments
and notes, below) and run

    xsptune sets design RECIPE.json

Edit the recipe and run it again to change the sounds ("softer", "lower", "shorter"); the set in the sets
folder is replaced and XSPtune offers to update it.

**Use sounds you already have** (recordings, downloads, AI sound-effect generators; only audio you may use):

    xsptune sets convert --name "My set" [--author "Me"] [--credits "…"] [--readme README.md] \
        power_on=hello.wav bt_conn=ding.m4a du=click.mp3

It decodes any format ffmpeg reads, removes leading silence, cuts sounds that are too long (150 ms fade-out,
and says so; pick the best part first if a sound is long), pads short ones and sets the loudness.

Both calibrate loudness so every tone of every set sounds equally loud through the speaker, validate the
set exactly like the app and write the preview. A set may include only some tones; the others keep their
current sound.

## Credits and sources

* **Credits.** If a set uses anything you did not make (samples, recordings, sounds from a generator), its
  licence usually asks for credit (CC BY does). Put it in `set.json` as `"credits"`: who made it, where it
  comes from and the licence, e.g. `"Rhodes samples: jRhodes3d by Jeffrey Learman, CC BY 4.0,
  https://github.com/sfzinstruments/jlearman.jRhodes3d"` (`--credits` for `convert`, a `"credits"` field in a
  recipe). XSPtune shows the author and credits under the sound selector and keeps a `README.md` or
  `LICENSE` from the set folder when it imports it (`--readme` adds one). Do not use material whose licence
  does not allow it.
* **Sources.** Keep what you need to rebuild the set in a folder next to it named `<set folder>-source`
  (for example `{SETS_FOLDER}/jazz-source`): the recipe or the script that renders the sounds, the input
  audio or samples it uses (with their licence), and a `README.md` with the exact commands. XSPtune ignores
  folders without `set.json`, so it never offers it for import. Without it, changing one tone later means
  starting over.

## Tones and their maximum length

| Tone | When it plays | Max length |
|---|---|---|
| `power_on` | Turning on | 3.42 s |
| `power_off` | Turning off | 1.69 s |
| `bt` | Bluetooth mode | 1.48 s |
| `bt_conn` | Bluetooth connected | 1.30 s |
| `bt_dconn` | Bluetooth disconnected | 1.73 s |
| `paired` | Paired | 1.48 s |
| `tws_conn` | Stereo pair connected | 2.84 s |
| `tws_dconn` | Stereo pair disconnected | 3.35 s |
| `tws_pair` | Stereo pairing | 2.45 s |
| `low_power` | Low battery | 2.23 s |
| `du` | Short beep (volume steps) | 0.90 s |

Incoming call and the number tones use another format and cannot be replaced.

## Recipe format

A JSON file. A complete example (an 8-bit style set with two instruments and pitch glides):

```json
{EXAMPLE}
```

* `format` must be 1; `name` 1–40 characters (it is the name shown in XSPtune); `author` and `credits`
  optional.
* **voices**: the built-in `marimba`, `bell`, `beep`, `blip` (XSPtune's own sets use them) or your own. A
  voice is a sum of sine *partials*, each `[frequency ratio, amplitude, decay s]`: ratio 1 is the note, 2 an
  octave up; odd ratios (3, 5, 7) sound hollow/8-bit, non-integer ones (2.76, 3.93) like bells and bars.
  Decay is the time a partial takes to fall to 37 % (0 = it holds, like an organ or a beep). `attack` and
  `release` are fade times in seconds; `detune` (Hz) adds a shimmering copy; `vibrato` is `[rate Hz, depth]`
  (0.005 = 0.5 %). At most 12 partials.
* **tones**: for each tone, `voice`, `notes` and optional `peak` (dBFS, shapes the mix only; the final
  loudness is calibrated). A note is `[start s, note, gain, length s]` or
  `{"at": s, "note": …, "gain": …, "length": s, "to": note}`, where `to` glides the pitch (recipe voices
  only). Notes are names (`C5`, `F#4`, `A#6`) or Hz, between 100 Hz and 7.5 kHz; they may overlap (chords).
  At most 64 notes per tone; notes must start within the tone's maximum length.

## Designing for this speaker

* The driver is small: keep the main energy between about 500 Hz and 4 kHz (`C5`–`C8`). Below 400 Hz you
  hear almost nothing, and a set built on low notes stays quieter than the others (the tool warns).
* Audio is 16 kHz: partials above 8 kHz are dropped automatically (also during glides).
* 32 kbit/s MP3 smears noise and dense chords: prefer few, clear notes.
* Attacks of 2–5 ms sound crisp (0 ms clicks). Let notes decay or fade out.
* Keep the meaning consistent: rising = on/connected, falling = off/disconnected, a repeated pattern =
  pairing, low notes = low battery, a short single tap = `du`.
* Make original sounds: do not copy or closely imitate another product's sounds.

## For AI agents

1. Check that `lame` and `ffmpeg` are installed (`which lame ffmpeg`); if not, stop and tell the user.
2. Create new sounds with a recipe or use the user's files with `convert`. Never modify the user's
   original files. Keep the recipe, scripts and inputs in `<set folder>-source` (see "Credits and sources"),
   not only in a temporary folder.
3. If you use third-party material, check that its licence allows it and fill in `credits` (and a
   `README.md` with the details); fill in `author` with the user's name if they give it.
4. Run the command (the user's instructions give its full path). If writing to the sets folder is blocked,
   ask for permission or use `--out` inside your workspace and give the user the full path.
5. Tell the user to switch to XSPtune → Tones, where the set appears ready to import and to listen with ▶
   (or to play `preview/all.wav`). Ask what to change, edit the recipe or score and run it again.
6. Never write to the speaker, and never create the MP3 files any other way: XSPtune rejects files that do
   not match the format below.

## Set format (what XSPtune validates)

A folder (or a `.zip` of it, at most 4 MiB) with `set.json` (`{"format": 1, "name": "…", "author": "…",
"credits": "…"}`; author up to 80 characters and credits up to 600, both optional) and one MP3 per tone named
`<tone>.mp3`. A `README.md`/`LICENSE` is kept with the set; a `preview/` folder is ignored. Each MP3:
MPEG-2 Layer III, 16 kHz mono, 32 kbit/s CBR, every frame starting with `FF F3 48 C4` and 144 bytes long (no
CRC, padding, ID3 tags or Xing/LAME frame), independent frames (`main_data_begin` 0, LAME `--nores`), and
exactly the tone's number of 36 ms frames: `power_on` 95, `power_off` 47, `bt` 41, `bt_conn` 36,
`bt_dconn` 48, `paired` 41, `tws_conn` 79, `tws_dconn` 93, `tws_pair` 68, `low_power` 62, `du` 25.
