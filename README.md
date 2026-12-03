# Phosphor Scope Music

Oscilloscope music: stereo audio where the **left channel is X** and the **right channel is Y**. Feed a track to an
oscilloscope in XY mode and the beam draws pictures. What you hear and what you see are the same signal, so the
shapes *are* the sound.

This project has two parts:

- **The Phosphor Scope** (`index.html`): a browser oscilloscope that imitates a real phosphor tube (glow, afterglow and
  colour) and plays a built-in demo song, or any XY WAV you give it.
- **A collection of original tracks and reels**

**Try it live:** https://nevets-public.github.io/phosphor-stereoscope/

---

## The Phosphor Scope

Open the page and click **Turn on sound** (browsers need a click before they play audio). The demo song starts at once.
To play your own file, click **Load audio**, or drop a WAV onto the screen.

| Control | Key | What it does |
|---|---|---|
| Pause | `Space` | Pause and resume |
| Sound | `S` | Turn the audio on or off (the picture keeps running) |
| Next part / Skip 10 s | `N` | Jump to the next section of the demo, or 10 seconds ahead in a file |
| Load audio | `O` | Play a WAV from your computer |
| Demo | `D` | Go back to the demo song after playing a file |
| Phosphor | `P` | Cycle the phosphor: **Chroma** (colour follows the signal, the default), P7 blue-white with a yellow-green afterglow, P31 green, P3 amber |
| Persist | `L` | Cycle the afterglow length, including off |
| Scale illum | `G` | Cycle the graticule brightness; with it off, the display grows to fill the window |
| Hear | `T` | Only for a file with a soundtrack: play the soundtrack (the default) or the beam signal itself |
| Blank jumps | `J` | Hide the quick jumps between separate strokes, like a vector monitor's blanking. Shows **Z** when the file's own Z channel does it |
| Invert | `I` | Flip both axes, like pressing INV on both scope channels |
| Volume | | Volume slider |

Settings are remembered in your browser.

**Picture-only files.** A WAV can carry a small `scop` chunk saying "this is for looking at, not listening to".
The page then starts with the sound off. The test reels below use it.

**Z channel (beam blanking).** A WAV can carry a third channel, Z, for the beam's brightness: 1 is full, 0 is
off, and values between dim the trace. The page uses the third channel as Z when the file has exactly 3 channels,
or when its comment (LIST/INFO `ICMT`) contains `channels=x,y,z`. `z=1=off` in the comment marks inverted
polarity, as some analog scope Z inputs expect. A segment between two samples is drawn at the lower of their two Z
values, so a single Z = 0 sample at the end of a jump blanks it. Z is never sent to the speakers. Files at other
sample rates are fine: Z is read straight from the file, so resampling can't wash out a one-sample blank.
With **Blank jumps** off, Z is ignored and you see the raw beam path, like a scope with nothing on its Z input.

**Soundtrack.** A WAV can also carry a soundtrack in two more channels, named `l` and `r` in the comment's channel
list, e.g. `channels=x,y,z,l,r` or `channels=x,y,l,r`. The beam is still drawn from X and Y (and Z), but the
speakers play the soundtrack, so a picture made from a film can play with the film's own sound. **Hear** (`T`)
switches the speakers back to the beam signal. Players that don't know these channels still draw the picture.
roto2wav writes them with `--soundtrack`.

---

## Tracks

All tracks are stereo WAV files: left = X, right = Y.

| File | Length | What it is |
|---|---|---|
| `event_horizon.wav` | 3:00 | **Event Horizon.** An extended sci-fi piece: nested circles that grow, collapse and drift (see Credits). |
| `phosphor_chords.wav` | 2:30 each | **Phosphor Chords.** The demo song played entirely with chords, from Ignition through to Fade. The variants add the demo's arpeggios, panning, rotation and a full 360° spin. |
| `vector_arcade.wav` | 1:02 | **Vector Arcade.** An attract-mode reel of made-up vector arcade games, a tribute to the XY monitor era. Picture only. |
| `scope_showcase.wav` | 1:47 | **Scope Showcase.** A test reel of symbols, shapes and figures. Picture only. |
| `test_scope.wav` | 0:08 | A short test file for checking a scope or the page. |

### Playing on a real oscilloscope

1. Connect the left channel to X (CH1) and the right channel to Y (CH2), and put the scope in **XY mode**.
2. Use a DC-coupled input if you have one.
3. Turn your player's volume down before you start, then bring it up.
4. Play the files directly, with no EQ, effects or "enhancers". Lossy formats (MP3, AAC) smear the pictures.

The 96 kHz files need a sound card that can output 96 kHz to look their best.

---

## More oscilloscope music

For many more great oscilloscope music and vector art pieces to watch and listen to, visit
**Chris Allen** on YouTube: https://www.youtube.com/@ChrisAllenMusic
