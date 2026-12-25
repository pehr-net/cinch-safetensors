"""Judges this library's reading and writing of safetensors files.

    judge.py questions FILE                       writes the questions
    judge.py judge FILE OURS CRATE OTHER OURS2 CRATE2 RESULT
                                                  holds the answers against each other and the rules

Three judges:

- `spec` below, written from the format's description (upstream README.md, "Format", and
  docs/safetensors.schema.json) without reading either library's code. Python's own `json` reads
  the text, told to hand over duplicates. Its verdict must be ours, file for file.
- The Rust crate, which this library follows. It must agree too, except where `lenient` names a
  rule of the format that the crate does not enforce.
- safetensors-cpp, written apart from both. It enforces less and knows fewer element types, so it is
  held only to what it reads: where it and this library both accept a file, they find the same.

OURS2 and CRATE2 are the accepted files written again, by this library and by the crate. The
verdict is printed, and its counts are written to RESULT (conformance/result.json).
"""

import collections
import datetime
import json
import os
import random
import re
import sys

SEED = 20261225
BITS = {'BOOL': 8, 'F4': 4, 'F6_E2M3': 6, 'F6_E3M2': 6, 'U8': 8, 'I8': 8, 'F8_E5M2': 8, 'F8_E4M3': 8,
        'F8_E8M0': 8, 'F8_E4M3FNUZ': 8, 'F8_E5M2FNUZ': 8, 'I16': 16, 'U16': 16, 'F16': 16, 'BF16': 16,
        'I32': 32, 'U32': 32, 'F32': 32, 'C64': 64, 'F64': 64, 'I64': 64, 'U64': 64}
TOP = 2**63 - 1


# The questions --------------------------------------------------------------------------------

def framed(b):
    return len(b).to_bytes(8, 'little') + b


def whole(header, data=b''):
    if isinstance(header, str):
        header = header.encode('utf-8', 'surrogatepass')
    return framed(header) + data


def plain(rng):
    """A file by the rules: its header as (name, dtype, shape, from, to) rows, notes, and data."""
    rows, at = [], 0
    names = set()
    for _ in range(rng.choice([0, 1, 1, 2, 3, 5, 9])):
        name = rng.choice(['w', 'layer.0.weight', 'é', '😀', 'a"b', 'tab\t', '\u0001', '', 'x\\y', '/']) + str(rng.randrange(40))
        if name in names:
            continue
        names.add(name)
        dtype = rng.choice(list(BITS))
        shape = [rng.choice([0, 1, 1, 2, 3, 4, 8]) for _ in range(rng.choice([0, 1, 2, 2, 3, 4]))]
        if BITS[dtype] % 8:
            shape.append(4)
        size = BITS[dtype]
        for d in shape:
            size *= d
        rows.append([name, dtype, shape, at, at + size // 8])
        at += size // 8
    notes = {rng.choice(['format', 'k', 'é', 'n"']) + str(i): rng.choice(['pt', '', 'a\nb', '\\'])
             for i in range(rng.choice([0, 0, 0, 1, 2]))}
    return rows, notes, bytes(rng.randrange(256) for _ in range(at))


def spelt(rng, rows, notes):
    """The header's text, members and white space in some order the format allows."""
    gap = (lambda: rng.choice(['', '', ' ', '\n', '\t', '\r '])) if rng.random() < 0.3 else (lambda: '')
    text = lambda s: json.dumps(s, ensure_ascii=rng.random() < 0.5)
    def obj(pairs):
        return '{' + gap() + ','.join(gap() + k + gap() + ':' + gap() + v + gap() for k, v in pairs) + '}'
    def arr(xs):
        return '[' + gap() + ','.join(gap() + str(x) + gap() for x in xs) + ']'
    members = []
    for name, dtype, shape, a, z in rows:
        fields = [('"dtype"', text(dtype)), ('"shape"', arr(shape)), ('"data_offsets"', arr([a, z]))]
        rng.shuffle(fields)
        members.append((text(name), obj(fields)))
    if notes:
        members.append(('"__metadata__"', obj([(text(k), text(v)) for k, v in notes.items()])))
    rng.shuffle(members)
    return gap() + obj(members) + ' ' * rng.randrange(9)


NUMBERS = ['0', '1', '7', '8', '16', '-1', '-0', '1.0', '1e2', '01', '4294967296', str(2**62), str(TOP), str(TOP + 1),
           str(2**64 - 1), str(2**64), '9' * 40, '""', 'null', '[]', '{}', 'true']
PIECES = ['{', '}', '[', ']', ',', ':', '"', '\\', '\\u', '\\ud83d', '\\udc00', ' ', '\n', '\x00', '\x1f', '\x7f', 'null',
          '"dtype"', '"shape":[1],', '"extra":1,', '"__metadata__":{},', '"__metadata__":null,', '"a":"b"', '\ud800', '/']


def broken(rng, text, data):
    """The same file with a fault or two, most of which make it one no reader may accept."""
    for _ in range(rng.choice([1, 1, 1, 2])):
        way = rng.randrange(7)
        if way == 0 and re.search(r'\d+', text):
            m = rng.choice(list(re.finditer(r'\d+', text)))
            text = text[:m.start()] + rng.choice(NUMBERS) + text[m.end():]
        elif way == 1:
            i = rng.randrange(len(text) + 1)
            text = text[:i] + rng.choice(PIECES) + text[i:]
        elif way == 2 and text:
            i = rng.randrange(len(text))
            text = text[:i] + text[i + rng.choice([1, 1, 2, 9]):]
        elif way == 3:
            data = data[:-1] if data and rng.random() < 0.5 else data + b'}'
        elif way == 4:
            # A member given twice, whole.
            m = re.search(r'"[^"\\]*"\s*:\s*(\{[^{}]*\}|\[[^\[\]]*\]|"[^"\\]*")\s*', text)
            if m:
                text = text[:m.start()] + m.group() + ',' + text[m.start():]
        elif way == 5:
            m = re.search(r'\[([^\[\]]*),([^\[\]]*)\]', text)
            if m:
                text = text[:m.start()] + '[' + m.group(2) + ',' + m.group(1) + ']' + text[m.end():]
        else:
            m = re.search(r'\{\s*"(dtype|shape|data_offsets)"[^{}]*\}', text)
            if m:
                text = text[:m.start()] + rng.choice(['["F32",[1],[0,4]]', 'null', '{}', '"F32"', '1']) + text[m.end():]
    return whole(text, data)


def shapes():
    """Shapes whose product wraps to a small number in 64 bits, over data of that size: the
    reader that multiplies without looking accepts each of them."""
    for dtype, bits in (('U8', 8), ('F32', 32), ('U64', 64)):
        for factors in ([2**32, 2**32, 16], [2**63, 2, 1], [2**33, 2**31, 3], [2**61 + 2], [2**62 + 1, 4], [2**32 + 1, 2**32 - 1],
                        [0, 2**62, 2**62], [2**62, 2**62, 0], [2**62, 0, 2**62], [TOP, 0], [0, TOP], [2**64 - 1, 0], [0, 2**64 - 1]):
            product = 1
            for f in factors:
                product *= f
            for size in {(product * bits // 8) % 2**64, (product * bits % 2**64) // 8, (product % 2**64) * bits // 8}:
                if size <= 4096:
                    head = json.dumps({'a': {'dtype': dtype, 'shape': factors, 'data_offsets': [0, size]}})
                    yield whole(head, bytes(size))


def questions():
    rng = random.Random(SEED)
    yield b''
    for n in (1, 7, 8, 9):
        yield bytes(n)
    for n in (1, 2, 60, 100_000_000, 100_000_001, 2**31, 2**63 - 1, 2**63, 2**64 - 8, 2**64 - 1):
        yield n.to_bytes(8, 'little') + b'{}'
    yield whole(b'\xff')
    yield whole(b'{"\xed\xa0\x80":1}')
    yield whole(b'\xef\xbb\xbf{}')
    yield from shapes()
    for deep in (50, 127, 128, 200, 100_000):
        for a, z in (('[', ']'), ('{"a":', '}')):
            yield whole('{"a":' + a * deep + '1' + z * deep + '}')
            yield whole('{"a":{"dtype":"U8","shape":[0],"data_offsets":[0,0],"x":' + a * deep + '1' + z * deep + '}}')
    # As many tensors as the names allow, in an order that is not their data's.
    many = [(f't{i}', i * 7919 % 20011) for i in range(20011)]
    yield whole(json.dumps({k: {'dtype': 'U8', 'shape': [1], 'data_offsets': [o, o + 1]} for k, o in many}), bytes(20011))
    for _ in range(12000):
        rows, notes, data = plain(rng)
        yield whole(spelt(rng, rows, notes), data)
    for _ in range(60000):
        rows, notes, data = plain(rng)
        yield broken(rng, spelt(rng, rows, notes), data)


# The format, from its description -----------------------------------------------------------------

class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def whole_number(x):
    need(type(x) is int and x >= 0, 'not a whole number')
    need(x <= TOP, 'past 2^63 - 1')
    return x


def as_members(x, why):
    need(isinstance(x, tuple), why)
    keys = [k for k, _ in x]
    need(len(set(keys)) == len(keys), 'given twice')
    return dict(x)


def spec(b):
    """What the file holds, as `ok` lines say it, or Refused with the rule it breaks."""
    need(len(b) >= 8, 'no header length')
    n = int.from_bytes(b[:8], 'little')
    need(n <= 100_000_000, 'header past the limit')
    need(8 + n <= len(b), 'header past the end')
    try:
        text = b[8:8 + n].decode('utf-8')
    except UnicodeDecodeError:
        raise Refused('not UTF-8') from None
    # Python's reader is asked for pairs, so duplicates are seen, and for `-0` as a fraction.
    def integer(s):
        return -1 if s.startswith('-') else int(s) if len(s) < 4000 else TOP + 1
    try:
        got = json.loads(text, object_pairs_hook=tuple, parse_int=integer, parse_constant=lambda s: need(False, 'not JSON'))
    except (ValueError, RecursionError):
        raise Refused('not JSON') from None
    need(not text.startswith('\ufeff'), 'not JSON')
    head = as_members(got, 'not an object')
    size = len(b) - 8 - n
    notes = {}
    rows = []
    for name, value in head.items():
        need(not any('\ud800' <= c <= '\udfff' for c in name), 'half a surrogate pair')
        if name == '__metadata__':
            notes = as_members(value, 'notes not an object')
            need(all(isinstance(v, str) for v in notes.values()), 'a note not text')
            need(not any('\ud800' <= c <= '\udfff' for k, v in notes.items() for c in k + v), 'half a surrogate pair')
            continue
        t = as_members(value, 'a tensor not an object')
        need(set(t) <= {'dtype', 'shape', 'data_offsets'}, 'another member')
        need(len(t) == 3, 'a member missing')
        need(isinstance(t['dtype'], str) and t['dtype'] in BITS, 'an unknown dtype')
        need(isinstance(t['shape'], list) and isinstance(t['data_offsets'], list), 'not an array')
        shape = [whole_number(d) for d in t['shape']]
        need(len(t['data_offsets']) == 2, 'not two offsets')
        a, z = (whole_number(o) for o in t['data_offsets'])
        rows.append((a, z, name, t['dtype'], shape))
    # Every byte of the data in one tensor and no other: end to end, in some order.
    rows.sort(key=lambda r: r[:2])
    at = 0
    for a, z, _, dtype, shape in rows:
        need(a == at and z >= a, 'a hole or an overlap')
        product = 1
        for d in shape:
            product *= d
            need(product <= TOP, 'too large to count')
        need(product * BITS[dtype] <= TOP, 'too large to count')
        need(product * BITS[dtype] == 8 * (z - a), 'offsets that do not fit')
        at = z
    need(at == size, 'data not covered')
    return (8 + n, tuple(sorted(notes.items())), tuple(sorted((k, d, tuple(s), a, z) for a, z, k, d, s in rows)))


# Rules of the format the crate leaves to its users, and the reading each comes from.
LENIENT = {
    'given twice': 'README: "Duplicate keys are disallowed"; the crate keeps the last of two',
    'another member': 'the schema allows a tensor three members; the crate passes over others',
    'a tensor not an object': "the schema; serde also reads a tensor's members from an array, in order",
    'notes not an object': 'the schema; the crate reads null as no notes',
    'an unknown dtype': 'the schema wants text; serde also reads {"F32": null}',
    'past 2^63 - 1': 'ours: positions are signed 64-bit; the crate counts to 2^64 - 1',
    'too large to count': 'ours, the same limit',
}


# The judge -----------------------------------------------------------------------------------------

def told(line):
    """An `ok` line as `spec` gives it; None for a refusal."""
    if not line.startswith('ok '):
        return None
    _, start, notes, tensors = line.split(' ')
    text = lambda h: bytes.fromhex(h).decode()
    ns = [tuple(text(h) for h in x.split('=')) for x in notes.rstrip(';').split(';')] if notes != '-' else []
    ts = []
    for x in tensors.rstrip(';').split(';') if tensors != '-' else []:
        k, d, s, a, z = x.split(':')
        ts.append((text(k), d, tuple(int(v) for v in s.split(',') if v), int(a), int(z)))
    return int(start), tuple(sorted(ns)), tuple(sorted(ts))


def frames(b):
    out, i = [], 0
    while i < len(b):
        n = int.from_bytes(b[i:i + 8], 'little')
        out.append(b[i + 8:i + 8 + n])
        i += 8 + n
    return out


def main():
    if sys.argv[1] == 'questions':
        with open(sys.argv[2], 'wb') as out:
            for q in questions():
                out.write(framed(q))
        return 0
    asked = frames(open(sys.argv[2], 'rb').read())
    ours, crate, other = (open(p).read().splitlines() for p in sys.argv[3:6])
    ours2, crate2 = (frames(open(p, 'rb').read()) for p in sys.argv[6:8])
    for what, got in (('ours', ours), ('crate', crate), ('other', other), ('ours written', ours2), ('crate written', crate2)):
        if len(got) != len(asked):
            print(f'FAIL: {what} answered {len(got)} of {len(asked)} files')
            return 1
    faults = []
    count = collections.Counter()
    lenient = collections.Counter()
    for i, b in enumerate(asked):
        try:
            want, why = spec(b), None
        except Refused as e:
            want, why = None, str(e)
        mine, theirs, third = told(ours[i]), told(crate[i]), told(other[i])
        count['accepted' if want else 'refused'] += 1
        if mine != want:
            faults.append((i, 'the format', why, b))
        if theirs != want:
            if want is None and why in LENIENT:
                lenient[why] += 1
            else:
                faults.append((i, 'the crate', why, b))
        if other[i] == 'died':
            count['safetensors-cpp died'] += 1
        elif mine and third:
            count['read by safetensors-cpp too'] += 1
            if mine != third:
                faults.append((i, 'safetensors-cpp', why, b))
        elif third:
            count['accepted by safetensors-cpp alone'] += 1
        if want:
            if spec_or_none(ours2[i]) is None or same_but_order(ours2[i], b) is False:
                faults.append((i, 'written again', why, b))
            if len(want[1]) <= 1:
                count['written again and compared with the crate, byte for byte'] += 1
                if ours2[i] != crate2[i]:
                    faults.append((i, "the crate's bytes", why, b))
    print(f'{len(asked)} files, made from seed {SEED}: ' + ', '.join(f'{v} {k}' for k, v in count.items()))
    print('refused by the format and by this library, accepted by the crate:')
    for why, k in lenient.most_common():
        print(f'  {k:6} {why}: {LENIENT[why]}')
    kinds = collections.Counter(f[1] for f in faults)
    with open(sys.argv[8], 'w') as out:
        json.dump(result(len(asked), count, lenient, kinds, len({f[0] for f in faults})), out, indent=1)
        out.write('\n')
    print('disagreements: ' + (', '.join(f'{v} with {k}' for k, v in kinds.items()) or 'none'))
    seen = collections.Counter()
    for i, who, why, b in faults:
        seen[who] += 1
        if seen[who] <= 4:
            print(f'  {i} {who}: spec {why or "accepts"}; ours {ours[i][:80]}; crate {crate[i][:80]}; other {other[i][:60]}; {b[8:200]!r}')
    return 1 if faults else 0


def result(total, count, lenient, kinds, wrong):
    """The tally's record. `passed` counts the files on which no judge found a fault, of those the
    crate judges too. The files it accepts and the format or this library refuses are `skipped`: only
    the format's rules judge them. `total` and `skipped` together are the whole set."""
    accepted = count['accepted']
    aside = sum(lenient.values())
    held = {
        "read: the format's own rules": (total, kinds['the format']),
        'read: the crate, the files it passes over aside': (total - aside, kinds['the crate']),
        'read: safetensors-cpp, where it accepts too': (count['read by safetensors-cpp too'], kinds['safetensors-cpp']),
        "written again: the format's own rules": (accepted, kinds['written again']),
        "written again: the crate's bytes, with one note or none":
            (count['written again and compared with the crate, byte for byte'], kinds["the crate's bytes"]),
    }
    return {
        'suite': f'{total} generated files: read and written again, judged by the format\'s own rules, '
                 'by the Rust crate it follows and by safetensors-cpp',
        'passed': total - aside - wrong, 'total': total - aside, 'date': datetime.date.today().isoformat(),
        **({'port_commit': os.environ['PORT_COMMIT']} if os.environ.get('PORT_COMMIT') else {}),
        'sections': {
            **{k: {'passed': n - f, 'total': n} for k, (n, f) in held.items()},
            'read: accepted by the crate and refused here, since they break the format\'s text or schema '
            'or pass this library\'s limit of 2^63 - 1': {'skipped': aside},
        },
    }


def spec_or_none(b):
    try:
        return spec(b)
    except Refused:
        return None


def same_but_order(written, first):
    """Whether two files hold the same notes and tensors with the same bytes."""
    def held(b):
        start, notes, rows = spec(b)
        return notes, [(k, d, s, b[start + a:start + z]) for k, d, s, a, z in rows]
    return held(written) == held(first)


if __name__ == '__main__':
    sys.exit(main())
