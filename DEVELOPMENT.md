# Development

Use Python 3.11 or newer. The CLI has no runtime dependencies outside the standard library. From the checkout, run the offline suite with an existing interpreter.

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

Use `uv sync --locked` to build the entry point, then `uv run project --help`. Tests use temporary homes and shared roots. Keep real project definitions and credentials out of fixtures.

## Implementation notes

- #2 provides the manifest reader, shared output contract and `project list`. Discovery checks immediate directories only. A blocked definition produces exit 1 without hiding healthy neighbors. Six tests passed on Python 3.14, including a closed-loop archive symlink and deliberately malformed data.
- #3 adds `init`. The same plan drives previews and exclusive writes. All 12 tests passed, including a concurrent destination and a replaced parent.
- #4 adds `setup`. All 18 tests passed with Git restricted to local test remotes. New clones use the existing GitHub SSH setup. The CLI reserves each new directory exclusively. A failed clone may leave an empty or partial checkout. Inspect it before retrying. Setup never removes or replaces that directory. Next, check local health without contacting remotes.
