#!/usr/bin/env python3
"""Writes the route cases, cases.json and the files it names, into routes/ beside itself. Run it after changing
it; both are committed. The answers are worked out here from the format's description, by none of
this library's code: the kit's `exports` step holds the library to them from Rust and from Python.
"""

import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent / 'routes'
SIZES = {'U8': 1, 'BOOL': 1, 'I16': 2, 'F32': 4, 'F64': 8, 'I64': 8}
cases = []


def text(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()


def whole(header, data, spaces=0):
    head = (header if isinstance(header, bytes) else text(header)) + b' ' * spaces
    return len(head).to_bytes(8, 'little') + head + data


def member(dtype, shape, start, end):
    return {'dtype': dtype, 'shape': shape, 'data_offsets': [start, end]}


def described(header, at):
    rows = [{'name': k, 'dtype': v['dtype'], 'shape': v['shape'], 'start': at + v['data_offsets'][0], 'end': at + v['data_offsets'][1]}
            for k, v in header.items() if k != '__metadata__']
    rows.sort(key=lambda r: (r['start'], r['end']))
    return text({'metadata': header.get('__metadata__'), 'tensors': rows})


def written(header, data):
    """The writer's layout: the widest element types first, then by name, spaces to a multiple of 8."""
    order = sorted((k for k in header if k != '__metadata__'), key=lambda k: (-SIZES[header[k]['dtype']], k.encode()))
    out, body = ({'__metadata__': header['__metadata__']} if '__metadata__' in header else {}), b''
    for k in order:
        a, b = header[k]['data_offsets']
        out[k] = member(header[k]['dtype'], header[k]['shape'], len(body), len(body) + b - a)
        body += data[a:b]
    return whole(out, body, -len(text(out)) % 8)


def case(name, export, args, answer):
    given = []
    for n, arg in enumerate(args):
        if isinstance(arg, bytes) and len(arg) > 40:
            file = f'{name.replace("/", "-")}-{n}.bin'
            if arg in seen:
                file = seen[arg]
            else:
                seen[arg] = file
                (HERE / file).write_bytes(arg)
            given.append({'file': file})
        else:
            given.append({'hex': arg.hex()} if isinstance(arg, bytes) else arg)
    if isinstance(answer, bytes):
        answer = {'output_len': len(answer), 'output_sha256': hashlib.sha256(answer).hexdigest()}
    cases.append({'name': name, 'export': export, 'args': given, **answer})


seen = {}
for old in HERE.glob('*.bin'):
    old.unlink()

DATA = bytes(range(37))
SMALL = {'__metadata__': {'format': 'pt', 'q"\\\n\x01é': '雪'}, 'flags': member('BOOL', [5], 32, 37),
         'weight': member('F32', [2, 3], 0, 24), 'bias\t': member('F64', [], 24, 32)}
small = whole(SMALL, DATA)
head = small[:-len(DATA)]
yes = {'accepted': True}
many = {f't{i}': member('U8', [0], 0, 0) for i in range(8000)}
notes = {'__metadata__': {str(i): '' for i in range(40000)}}
deep = {'d': member('U8', [1] * 100000, 0, 1)}

case('header_length/small', 'header_length', [small[:8], len(small)], {'returns': len(head) - 8})
case('header_length/past-the-end', 'header_length', [small[:8], len(head) - 1], {'returns': 0})
case('header_length/empty', 'header_length', [b'', 0], {'returns': 0})
case('check/small', 'check', [small, len(small)], yes)
case('check/header-only', 'check', [head, len(small)], yes)
case('check/no-tensors', 'check', [whole({}, b''), 10], yes)
case('check/terabytes', 'check', [(t := whole({'w': member('U8', [1 << 42], 0, 1 << 42)}, b'')), len(t) + (1 << 42)], yes)
case('check/many-tensors', 'check', [(t := whole(many, b'')), len(t)], yes)
case('check/many-notes', 'check', [(t := whole(notes, b'')), len(t)], yes)
case('check/many-dimensions', 'check', [(t := whole(deep, b'x')), len(t)], yes)


def refuse(name, code, header, data=b'', size=None):
    file = whole(header, data)
    case(f'check/{name}', 'check', [file, len(file) if size is None else size], {'error': code})


one = {'a': member('U8', [4], 0, 4)}
case('check/empty', 'check', [b'', 0], {'error': 1})
case('check/header-too-long', 'check', [(100000001).to_bytes(8, 'little'), 1 << 40], {'error': 2})
case('check/header-past-the-file', 'check', [small, len(head) - 1], {'error': 3})
refuse('not-utf8', 4, b'{"\xff":1}')
refuse('not-json', 5, b'{"a"}')
refuse('unknown-member', 6, {'a': {**one['a'], 'x': 1}}, b'1234')
refuse('member-twice', 7, b'{"a":{"dtype":"U8","dtype":"U8","shape":[4],"data_offsets":[0,4]}}', b'1234')
refuse('no-shape', 8, {'a': {'dtype': 'U8', 'data_offsets': [0, 4]}}, b'1234')
refuse('unknown-dtype', 9, {'a': member('U9', [4], 0, 4)}, b'1234')
refuse('number-too-large', 10, {'a': member('U8', [1 << 63], 0, 4)}, b'1234')
refuse('name-twice', 11, b'{"a":{"dtype":"U8","shape":[0],"data_offsets":[0,0]},"a":{"dtype":"U8","shape":[0],"data_offsets":[0,0]}}')
refuse('product-wraps', 12, {'a': member('U8', [1 << 32, 1 << 32, 16], 0, 0)})
refuse('part-of-a-byte', 13, {'a': member('F4', [3], 0, 1)}, b'1')
refuse('size-differs', 14, {'a': member('F32', [4], 0, 4)}, b'1234')
refuse('overlap', 15, {**one, 'b': member('U8', [4], 2, 6)}, b'123456')
refuse('data-left-over', 16, one, b'12345')
case('check/start-cut', 'check', [head[:-1], len(small)], {'error': 18})

case('describe/small', 'describe', [head, len(small)], described(SMALL, len(head)))
case('describe/no-tensors', 'describe', [whole({}, b''), 10], described({}, 10))
case('describe/start-cut', 'describe', [small[:8], len(small)], {'error': 18})
case('describe/not-json', 'describe', [whole(b'[]', b''), 10], {'error': 5})
case('describe/many-tensors', 'describe', [(t := whole(many, b'')), len(t)], described(many, len(t)))
case('describe/many-notes', 'describe', [(t := whole(notes, b'')), len(t)], described(notes, len(t)))
case('describe/many-dimensions', 'describe', [(t := whole(deep, b'x')), len(t)], described(deep, len(t) - 1))

case('serialize/small', 'serialize', [text(SMALL), DATA], written(SMALL, DATA))
case('serialize/no-tensors', 'serialize', [b'{}', b''], written({}, b''))
case('serialize/overlap', 'serialize', [text({**one, 'b': member('U8', [4], 2, 6)}), b'123456'], {'error': 15})
case('serialize/empty-header', 'serialize', [b'', b''], {'error': 5})
case('serialize/many-tensors', 'serialize', [text(many), b''], written(many, b''))
case('serialize/many-notes', 'serialize', [text(notes), b''], written(notes, b''))
case('serialize/many-dimensions', 'serialize', [text(deep), b'x'], written(deep, b'x'))

(HERE / 'cases.json').write_text(json.dumps(
    {'_': 'DO NOT CHANGE - Autogenerated by conformance/make_routes.py; edit that instead. Cases for '
          'cinch-safetensors.cinch, run from Rust and Python by the kit\'s exports step.',
     'cases': cases}, indent=1, ensure_ascii=False) + '\n')
print(len(cases), 'cases')
