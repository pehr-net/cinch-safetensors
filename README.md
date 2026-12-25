# cinch-safetensors

Reads and writes safetensors files in Cinch, after the Rust crate `safetensors` 0.8.0
(upstream.json; Apache-2.0). No networking and no tensor arithmetic. An independent port, not
affiliated with or endorsed by the safetensors project or the Cinch project.

## Status

As of 2026-12-25 the library compiles with the pinned Stage 3 and its 53 tests pass. Not started:
reading a mapped file, exports for Rust and Python, package.toml.

## What is proved, and what is tested

`prove` builds each claim's check with plain Stage 3, and each deliberately false version of it, which must
be refused. port.json's `proofs` states the claims in full; proofs/result.json is the last run. On
2026-12-25 all seven were accepted and all 14 false versions refused.

| Claim, on any file whatever | State |
| --- | --- |
| Every byte loaded, stored and copied is in bounds | proved |
| No input reaches a trap (running out of memory or stack aside) | proved |
| Every loop ends | proved |
| No input or output, no clock, no C symbol (three claims) | proved |
| An accepted tensor's size is the exact product of its shape and element size, never one that wrapped round | proved, as part of the next row |
| Every tensor of an accepted file lies inside the data, and no two overlap | partial: each step is proved, the whole list tested by `conformance` |
| Writing and reading again gives the same tensors | tested by `conformance` |
| The files accepted are those the format allows | tested by `conformance` |
| No stated length sets how much memory is taken before the bytes are there | not proved; read from the source |

Three rows stop at tests, since we have no proof yet over a list of any length. That every loop ends is by reading: each has a
stated measure over positions or a count, or goes on with the rest of a list.

**Data that is not aligned, and elements of less than a byte.** The format promises no alignment: a tensor
starts where the one before it ends, so elements are loaded at any address, and `aligned` says whether a
tensor starts at a multiple of its element's size. Types of less than a byte (F4, F6) must fill whole
bytes over the whole tensor. The format does not say how they are packed, so the library gives their
bytes and no elements.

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
