"""Export the same parametric scene as a self-contained, Y-up glTF 2.0 binary."""
from __future__ import annotations

import functools
import json
import math
import struct

from visual import STYLES, _make, _pigment


def _axis(point):
    x, y, z = point
    return x, z, -y


def _subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _same(a, b):
    return all(abs(x - y) < 1e-7 for x, y in zip(a, b))


@functools.lru_cache(maxsize=400)
def _linear_color(tint, shade, style):
    # glTF vertex colors are linear; Pillow's display pigments are sRGB.
    channels = [c / 255 for c in _pigment(tint, shade, style)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels)


class Buffer:
    def __init__(self):
        self.data = bytearray()
        self.views = []
        self.accessors = []

    def add(self, values, kind, component=5126, target=None, bounds=False):
        fmt = {5126: 'f', 5125: 'I'}[component]
        dim = {'SCALAR': 1, 'VEC3': 3}[kind]
        packer = struct.Struct('<' + fmt * dim)
        offset = len(self.data)
        for item in values:
            self.data.extend(packer.pack(*item))
        view = {'buffer': 0, 'byteOffset': offset, 'byteLength': len(self.data) - offset}
        if target:
            view['target'] = target
        entry = {'bufferView': len(self.views), 'byteOffset': 0, 'componentType': component,
                 'count': len(values), 'type': kind}
        if bounds:
            # Derive extents at the same precision as the actual binary stream.
            stored = list(packer.iter_unpack(self.data[offset:]))
            entry['min'] = [min(point[i] for point in stored) for i in range(dim)]
            entry['max'] = [max(point[i] for point in stored) for i in range(dim)]
        self.views.append(view)
        self.accessors.append(entry)
        return len(self.accessors) - 1


def _primitive(start_elements, end_elements, anchor, style, lines):
    positions, colors, indices, normals, shifts = [], [], [], [], []
    for initial, final in zip(start_elements, end_elements):
        points, tint, shade, _ = initial
        origin = len(positions)
        gl_points = [_axis(_subtract(p, anchor)) for p in points]
        tris = []
        normal = None
        if not lines:
            # At the poles an input quad has coincident points; omit collapsed triangles.
            for i in range(1, len(points) - 1):
                cross = _cross(_subtract(gl_points[i], gl_points[0]),
                               _subtract(gl_points[i + 1], gl_points[0]))
                length = math.sqrt(sum(x*x for x in cross))
                if length > 1e-12:
                    normal = tuple(x / length for x in cross)
                    tris.append((0, i, i + 1))
            if normal is None:
                continue
        color = _linear_color(tint, 1 if lines else shade, style)
        positions.extend(gl_points)
        shifts.extend(_axis(_subtract(f, s)) for s, f in zip(points, final[0]))
        colors.extend([color] * len(points))
        if lines:
            indices.extend([(origin,), (origin + 1,)])
        else:
            indices.extend((origin + i,) for tri in tris for i in tri)
            normals.extend([normal] * len(points))
    return positions, colors, indices, normals, shifts


def _pad(block, pad):
    return block + pad * ((-len(block)) % 4)


def scene_glb(scene, browser_preview=False) -> bytes:
    """Export one authored scene, preserving object translation and changing water height."""
    objects = scene.get('objects') or []
    if not isinstance(objects, list) or len(objects) > 100:
        raise ValueError('GLB için bir sahnede en fazla 100 nesne olabilir.')
    first = _make(objects, 0, complete=True)
    if not first.groups:
        raise ValueError('GLB sahnesine en az bir geçerli nesne ekle.')
    last = _make(objects, 1, complete=True)
    style = scene.get('style', 'diorama')
    if style not in STYLES:
        style = 'diorama'
    try:
        seconds = float(scene.get('seconds', 1))
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Sahne süresi sayısal olmalı.') from None
    if not math.isfinite(seconds) or not .1 <= seconds <= 300:
        raise ValueError('Sahne süresi 0,1–300 saniye arasında olmalı.')

    buffer = Buffer()
    nodes, meshes, samplers, channels = [], [], [], []
    timeline = None
    materials = [{'name': 'Boyalı yüzey', 'pbrMetallicRoughness': {
        'metallicFactor': 0, 'roughnessFactor': .88}}]
    for group in first.groups:
        shape, anchor, faces, lines = group
        geometry = [_primitive(first.faces[faces], last.faces[faces], anchor, style, False)]
        if first.lines[lines]:
            geometry.append(_primitive(first.lines[lines], last.lines[lines], anchor, style, True))
        all_shifts = [delta for _, _, _, _, shifts in geometry for delta in shifts]
        delta = all_shifts[0]
        rigid = all(_same(s, delta) for s in all_shifts)
        moving = not rigid or not _same(delta, (0, 0, 0))
        if browser_preview and not rigid:
            # The browser viewer supports vertex morphs on meshes, but its line renderer does not.
            geometry = geometry[:1]
        if len(geometry) > 1 and len(materials) == 1:
            materials.append({'name': 'Çizgi', 'extensions': {'KHR_materials_unlit': {}},
                              'pbrMetallicRoughness': {'metallicFactor': 0}})
        primitives = []
        for mode, (positions, colors, indices, normals, shifts) in enumerate(geometry):
            attrs = {'POSITION': buffer.add(positions, 'VEC3', target=34962, bounds=True),
                     'COLOR_0': buffer.add(colors, 'VEC3', target=34962)}
            prim = {'attributes': attrs, 'indices': buffer.add(indices, 'SCALAR', 5125, 34963),
                    'mode': 4 if mode == 0 else 1, 'material': mode}
            if normals:
                attrs['NORMAL'] = buffer.add(normals, 'VEC3', target=34962)
            if not rigid:
                prim['targets'] = [{'POSITION': buffer.add(shifts, 'VEC3', target=34962, bounds=True)}]
            primitives.append(prim)
        mesh = {'name': shape, 'primitives': primitives}
        node = {'name': f'{shape} {len(nodes)+1}', 'mesh': len(meshes), 'translation': _axis(anchor)}
        if not rigid:
            mesh['weights'] = [0]
        if moving:
            if timeline is None:
                timeline = buffer.add([(0,), (seconds,)], 'SCALAR', bounds=True)
            if rigid:
                start = _axis(anchor)
                end = tuple(a + b for a, b in zip(start, delta))
                output = buffer.add([start, end], 'VEC3')
                path = 'translation'
            else:
                output = buffer.add([(0,), (1,)], 'SCALAR')
                path = 'weights'
            channels.append({'sampler': len(samplers), 'target': {'node': len(nodes), 'path': path}})
            samplers.append({'input': timeline, 'output': output, 'interpolation': 'LINEAR'})
        meshes.append(mesh)
        nodes.append(node)
    name = str(scene.get('title') or 'Atölye')
    gltf = {'asset': {'version': '2.0', 'generator': 'Atölye'}, 'scene': 0,
            'scenes': [{'name': name, 'nodes': list(range(len(nodes)))}],
            'nodes': nodes, 'meshes': meshes, 'materials': materials, 'accessors': buffer.accessors,
            'bufferViews': buffer.views, 'buffers': [{'byteLength': len(buffer.data)}]}
    if len(materials) > 1:
        gltf['extensionsUsed'] = ['KHR_materials_unlit']
    if channels:
        gltf['animations'] = [{'name': name, 'channels': channels, 'samplers': samplers}]
    meta = _pad(json.dumps(gltf, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), b' ')
    binary = _pad(bytes(buffer.data), b'\x00')
    length = 28 + len(meta) + len(binary)
    return b''.join([struct.pack('<4sII', b'glTF', 2, length),
                     struct.pack('<I4s', len(meta), b'JSON'), meta,
                     struct.pack('<I4s', len(binary), b'BIN\x00'), binary])
