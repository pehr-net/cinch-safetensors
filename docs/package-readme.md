# cinch-safetensors

Checks, describes and writes safetensors files, by a library written in Cinch. Linux, 64-bit.

```python
import json, mmap
import cinch_safetensors as st

with open("model.safetensors", "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
    st.check(m, len(m))                       # raises CinchError, with a code, if anything is wrong
    for t in json.loads(st.describe(m, len(m)))["tensors"]:
        print(t["name"], t["dtype"], t["shape"], m[t["start"]:t["end"]][:8])
```

| Function | Gives |
| --- | --- |
| `check(start, size)` | nothing when the file is sound; an error with a code when it is not |
| `describe(start, size)` | JSON in UTF-8: the file's `metadata`, and each tensor's `name`, `dtype`, `shape`, and `start` and `end` in the file |
| `header_length(start, size)` | the header's length after the file's first 8 bytes; 0 when there can be none |
| `serialize(header_text, tensor_data)` | a file made from a header in the format's own JSON and the data its `data_offsets` count in |

`start` is the file's first bytes, or all of it, and `size` the length of the whole file. Only the
header is read, so a mapped file of any size costs no more than its header. To read a file a piece
at a time, take its first 8 bytes, ask `header_length`, and give `check` or `describe` that many
bytes after the 8.

After `check`, every tensor lies inside the file, none overlaps another, and each is as long as its
shape and element type say. A tensor may start at any byte: the format promises no alignment.

It gives no arrays: it has no torch, NumPy or JAX side as the `safetensors` package has, and no
`safe_open` or slices. It is stricter than that package: a name given twice, or a member the format
does not define, is refused. The Rust crate has the same functions and gives the same answers. The
codes are listed at the top of `cinch-safetensors.cinch`.

An independent port of the Rust crate `safetensors` 0.8.0, not affiliated with or endorsed by the
safetensors project. Apache-2.0.
