# Development

Use Python 3.11 or newer. The CLI has no runtime dependencies outside the standard library. From the checkout, run the offline suite with an existing interpreter.

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

Use `uv sync --locked` to build the entry point, then `uv run project --help`. Tests use temporary homes and shared roots. Keep real project definitions and credentials out of fixtures.

## Implementation notes

- #2 provides the manifest reader, shared output contract and `project list`. Discovery checks immediate directories only. A blocked definition produces exit 1 without hiding healthy neighbors. Six tests passed on Python 3.14, including a closed-loop archive symlink and deliberately malformed data. Next, build init with a reusable plan.
