# Local asset library

Use the Polyfork index to find free low-poly GLB meshes for a Forge game. Run these commands from the Forge checkout with Python 3.9 or later. On Windows, use `py -3` in place of `python3`.

```sh
python3 scripts/library.py refresh
python3 scripts/library.py search --query "camp water jug" --kind prop
python3 scripts/library.py acquire --project games/my-game --id camp-water-jug-1aba54
```

`refresh` downloads the publisher's public model index into the checkout's ignored `.forge/library/` directory. It validates the replacement before saving it. `search` uses the local index and matches names, IDs, model types, and kit names. It defaults to 10 results and accepts `--limit` and `--json`. Before the first refresh, the bundled Camp Water Jug is available offline. The catalog metadata is a discovery aid. The license check happens during acquisition. [Polyfork public catalog](https://github.com/lucas-martinic/polyfork-catalog)

## Acquire one model

Pass the exact model ID and an existing game directory with `game-forge/` records. The command fetches that model's GLB from Polyfork's CDN and verifies its source, embedded CC BY 4.0 terms, and creator attribution. It checks the GLB structure and rejects external resource references. The bundled jug can be copied offline from a fresh checkout. After an acquisition, running the same command checks and reuses the saved copy without a second download.

The command saves the GLB and its `receipt.json` together under `game-forge/library/polyfork/<id>/`. The receipt gives you the asset page, original download URL, creator, attribution, license and terms links, acquisition time, file size, and SHA-256 checksum. Use `--json` for machine-readable output. The receipt records the local acquisition. Record an actual Studio import in your game's asset inventory once you verify it.

This workflow acquires the free GLB. The ES modules, HD editions, thumbnails, and other files have separate Polyfork terms. If you share an original or adapted mesh, credit Polyfork, link the model and the CC BY 4.0 license, and indicate changes. [Polyfork licensing](https://polyfork.dev/licensing) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Verified run

On December 4, 2026, a refresh validated 3,836 model entries. An offline search for `camp water jug` returned the 694-triangle Camp Water Jug. A local acquisition fetched the publisher's 81,724-byte GLB and verified its embedded attribution. The SHA-256 was `f6eb8cb1cd82ba54758c00c7bb3352652a92bf4b323ebb94b448d462f64bfebf`. [Camp Water Jug source](https://polyfork.dev/asset/camp-water-jug-1aba54)
