# cinch-safetensors

Reads and writes safetensors files in Cinch, after the Rust crate `safetensors` 0.8.0
(upstream.json; Apache-2.0). No networking and no tensor arithmetic. An independent port, not
affiliated with or endorsed by the safetensors project or the Cinch project.

## Status

As of 2026-12-25 the library compiles with the pinned Stage 3 and its 56 tests pass. It is called from Rust
and Python; no package is published.

## From Rust and Python

`exports` builds a wheel and a crate and runs 41 cases from both languages, with the same right answers and
nothing leaked (conformance/routes/result.json). The answers are worked out in conformance/make_routes.py from
the format's description. docs/package-readme.md is the page a user reads, with an example.

| Function | Gives |
| --- | --- |
| `check(start, size)` | nothing when the file is sound; an error with a code when it is not |
| `describe(start, size)` | the metadata, and each tensor's name, type, shape and place in the file, as JSON |
| `header_length(start, size)` | how many bytes to read after the first 8; 0 when there can be no header |
| `serialize(header_text, tensor_data)` | a file made from a header in the format's own JSON and its data |

The first three take the file's first bytes, or all of it, and copy only the header, so a mapped file of any
size costs its header. Left out, though the `safetensors` package has them: arrays for torch, NumPy and JAX,
`safe_open` and slices. A caller cuts the mapped file at `start` and `end`.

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
  compared. The recorded result counts the 3,038 as skipped, and passes only among the other 69,037.
- **safetensors-cpp**, written apart from both, enforces less and knows fewer element types, so it
  is held only to the 5,234 files that both read: it finds the same in each.

## Feature coverage

<!-- coverage:begin -->
Counted by function, against the Rust crate safetensors 0.8.0, and the Python package of the same release where it has more: 56 public functions, of which 39 are planned here.

| | of all functions | of the planned ones |
|---|---|---|
| Code | 35% (20 of 56) | 51% (20 of 39) |
| Tests | 28% (16 of 56) | 41% (16 of 39) |
| Proved in bounds | 21% (12 of 56) | 30% (12 of 39) |
| Proved never to trap | 21% (12 of 56) | 30% (12 of 39) |
| Proved to end | 21% (12 of 56) | 30% (12 of 39) |
| Proved right | 0% (0 of 56) | 0% (0 of 39) |

Code: we have it, for a program in Cinch; what Rust and Python can call is said elsewhere on this page. Tests: its answers were compared with the reference or an official test set. The three proofs of safety are counted apart: in bounds (every read and write by index stays inside its buffer), never to trap (running out of memory or stack is not counted as one), and always to end. All three hold of 21% (12 of 56), which is the one figure the results page gives. Proved right: that it gives the right answer is proved. A proof is of the port's own code: what that calls in the standard library is outside it, unless the claim says otherwise. A function with no read by index, or nothing that can trap, is ticked only where a claim covers it, and a type or a constant has nothing to prove and is not. Computed from the committed list and results, never typed in.

**Not written yet:** `SafeTensors::names`, `SafeTensors::len and is_empty`, `Metadata::new`, `Metadata::offset_keys`, `Metadata::data_len`, `Metadata: Serialize`, `TensorInfo: Serialize and Deserialize`, `TensorView::new`, `TensorView::sliced_data`, `TensorView: equality`, `Dtype: equality`, `slice::TensorIndexer: an index, a range or a list`, `slice::TensorIndexer: Display, and from Rust ranges`, `slice::IndexOp::slice`, `slice::SliceIterator: its pieces in turn`, `slice::SliceIterator::remaining_byte_len`, `slice::SliceIterator::newshape`, `slice::slice_byte_ranges`, `slice::InvalidSlice and its Display`.

**Left out on purpose:**

- `serialize_to_file`: the library does no input or output (port.json, effects/capability-only); a caller writes the bytes `write` gives
- `Dtype::size`: deprecated in the crate for bitsize, since some elements are smaller than a byte
- `SafeTensorError: source, and from io and serde_json errors`: links to the errors of Rust's own libraries, which are not used here
- `Clone and Copy of every type`: the language shares a value instead of copying it, so there is nothing to call
- `Debug text of every type`: text for Rust's own debugging
- `Python: TensorSpec`: a tensor by the address of its memory; `write` takes its bytes
- `Python: safe_open, a file opened by its path, mapped or read in pieces`: the library does no input or output (port.json, effects/capability-only); a caller maps the file
- `Python: safe_open.get_tensor and get_tensors`, `Python: safetensors.numpy: save, save_file, load and load_file`, `Python: safetensors.torch: save, save_file, load and load_file`, `Python: safetensors.flax: save, save_file, load and load_file`, `Python: safetensors.tensorflow: save, save_file, load and load_file`, `Python: safetensors.paddle: save, save_file, load and load_file`, `Python: safetensors.mlx: save, save_file, load and load_file`: arrays of one framework; the bytes, type and shape it needs are here
- `Python: safe_open.get_slice, its shape, dtype and indexing`: arrays of one framework; the bytes, type and shape it needs are here; the slicing itself is counted in the crate's rows
- `Python: safetensors.torch: save_model and load_model`: a PyTorch module's weights, with those it shares found by their memory
- `Python: safetensors.torch: storage_ptr and storage_size`: the memory behind a PyTorch tensor
<!-- coverage:end -->

## Licence

Apache-2.0 (LICENSE). NOTICE says what is derived from the crate and what is only fetched.
