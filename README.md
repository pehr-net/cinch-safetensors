# cinch-safetensors

Reads and writes safetensors files in Cinch, after the Rust crate `safetensors` 0.8.0
(upstream.json; Apache-2.0). No networking and no tensor arithmetic. An independent port, not
affiliated with or endorsed by the safetensors project or the Cinch project.

## Status

As of 2026-12-25 the library compiles with the pinned Stage 3 and its 53 tests pass.

- **No proof has been stated or checked as a claim yet.** Bounds and the header loops' measures are
  checked by the compiler as it builds; the false programs, among them a shape product that wraps,
  are not written.
- Not started: reading a mapped file, exports for Rust and Python, package.toml.

## Conformance

`conformance` makes 72,075 files, asks this library about each, and writes each accepted one again.
On 2026-12-25 no judge found a fault (conformance/result.json; conformance/verdict.txt has the counts).
Three judges, of which only the second shares anything with what this library follows:

- **The format's own rules**, written separately in conformance/judge.py from upstream's description
  and schema, judge every file: whether it is accepted, what it holds, and whether the file written
  again holds the same.
- **The Rust crate**, which this library follows, must agree on every file but those it is known to
  pass over: it accepts 3,038 files that this library refuses. 3,002 of them break the format's own
  text or schema, 2,907 by giving a name twice; the other 36 hold numbers past 2^63 - 1, a limit of
  this library's. **Only the crate judges how a file is laid out:** the order of the tensors, the
  spaces after the header and the spelling of the JSON. The bytes are the same on the 18,038 accepted
  files with one note or none; the crate writes more notes in no fixed order, so those are not
  compared.
- **safetensors-cpp**, written apart from both, enforces less and knows fewer element types, so it
  is held only to the 5,234 files that both read: it finds the same in each.

## Licence

Apache-2.0 (LICENSE). NOTICE says what is derived from the crate and what is only fetched.
