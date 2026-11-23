# Custom sound sets

The guide to make sound sets (for people and AI agents) ships with XSPtune, so it works without this
repository: see [`src/xsptune/tonesets/guide.md`](../src/xsptune/tonesets/guide.md), or print it with
`xsptune sets guide` (it then shows this computer's sets folder). The example recipe is
[`src/xsptune/tonesets/example-arcade.json`](../src/xsptune/tonesets/example-arcade.json).

In the app: Tones → Sets ▾ → **Create with AI…** copies instructions for an agent (with the full path of the
`xsptune` command); sets written to the sets folder (`~/Documents/XSPtune/Sets`) appear in Tones ready to
import; a set folder or `.zip` can also be dragged onto Tones.

Developers: `xsptune.setmaker` does the synthesis, encoding and loudness calibration (`xsptune sets
design|convert`); `tools/tone_sets.py build` uses it to build XSPtune's own sets; `tonesets.validate` is the
check every imported set must pass.
