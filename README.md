# cinch-safetensors

Reads and writes safetensors files in Cinch, after the Rust crate `safetensors` 0.8.0
(upstream.json; Apache-2.0). No networking and no tensor arithmetic. An independent port, not
affiliated with or endorsed by the safetensors project or the Cinch project.

## Status

As of 2026-12-25 the library compiles with the pinned Stage 3 and its 53 tests pass. `conformance`
asked it about 72,075 files: it accepted and refused the same ones as the format's rules, written
separately in conformance/judge.py, on every file. The crate accepts some files the format's text
forbids (a name given twice, above all); the judge lists them.

- An empty `"__metadata__":{}` is kept when a file is written again, as the crate keeps it; the
  conformance run above is from before that change.
- **No proof has been stated or checked as a claim yet.** Bounds and the header loops' measures are
  checked by the compiler as it builds; the false programs, among them a shape product that wraps,
  are not written.
- Not started: reading a mapped file, exports for Rust and Python, NOTICE, package.toml.
