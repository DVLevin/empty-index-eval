# Reproduce a failure before changing the grader

Use Python 3.10+ with SQLite FTS5. Install from a local checkout in a virtual environment with `python3 -m pip install .`. The library and offline tests use the standard library. The [Ragas](COMPARISON.md) and [MT-Bench](REPLAY.md) reproductions are separate opt-in experiments.

```sh
python3 -m unittest -q
python3 -m empty_index_eval demo
python3 -m empty_index_eval challenge
python3 -m empty_index_eval timeline --challenge
python3 -m examples.histories
python3 gate.py
python3 plot.py --check
python3 build_replay.py --check
python3 check_docs.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

A new control should have a positive example, a counterexample and a rule for missing data. Include a test that would have failed before the change. When adding a judge, preserve answer identity separately from presentation order. Agree on the expected outcome before inspecting the model output.

## Browser demo

Edit `docs/index.html`, `docs/style.css` and `docs/replay.js` directly. Generate `docs/trials.js` with `python3 build_replay.py` and `controls.svg` with `python3 plot.py`. Never hand-edit those generated files. The retry data and bounded calls come from Python. The historical numbers come from the pinned [aggregate replay](REPLAY.md). Update the static fallback alongside any visible data change.

Preview on port 8000 of your local machine. Test zero and ten documents, toggle history, change all three reporting rules, stop repeated work, select all eight source conditions and play the film. Compare all three decision histories, all four policies and the mistake slider at 0, 16 and 100 units. Check keyboard navigation, narrow screens and reduced motion.

GitHub Pages serves the full `docs/` directory on `main`, including `.nojekyll`, the static page and local media listed in [ASSETS.md](ASSETS.md). The site uses no analytics, hosted model, external runtime or uploads. Keep raw trials, downloaded datasets, private documents and credentials outside the repository. Publish only public aggregates and fictional cases. The Python distribution ships just the library and license. Repository examples use the checkout.
