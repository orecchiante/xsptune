# Contributing

* Read [AGENTS.md](AGENTS.md): it lists the invariants that keep users' speakers safe.
* Run `python -m unittest discover -s tests -v` before opening a pull request.
* Never attach flash images, tone files or logs that contain MAC addresses or pairing data.
* New device? Open an issue with `xsptune status` output and the flash ID shown by `xsptune backup`.
* Mark every new claim in the docs as verified (on hardware) or inferred (from the SDK).

## Translations

Catalogs are keyed by the English text. Fixing a wording in an existing language is the most useful
contribution: only English and Spanish have been reviewed by a person so far.

To add a language:

1. Copy `src/xsptune/locales/es.json` to `src/xsptune/locales/<code>.json` (ISO 639-1, e.g. `de.json`).
2. Translate the values, keeping every `{placeholder}` and every `` `command` `` exactly as in the English key.
3. Add the native name to `NAMES` in `src/xsptune/i18n.py` (and to `RTL` if it is written right to left).
4. Run `python tools/i18n_extract.py --strict` and the test-suite. Try it with `xsptune --lang <code>`.
