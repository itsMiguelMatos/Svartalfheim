"""mesh.py — leitura, limpeza, otimização e exportação de malhas + renderizador de prévia.

Só depende de numpy e Pillow. Pensado para rodar em PC modesto (CPU), sem OpenGL.
"""
import json, struct, io
from pathlib import Path
import numpy as np

_CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}


class Mesh:
    def __init__(self, v, f, c=None):
        self.v = np.ascontiguousarray(v, np.float32)          # (N,3) posições
        self.f = np.ascontiguousarray(f, np.int32)            # (M,3) triângulos
        self.c = None if c is None else np.ascontiguousarray(c, np.float32)  # (N,3) cor 0..1

    @property
    def nv(self): return len(self.v)

    @property
    def nf(self): return len(self.f)


# --------------------------------------------------------------------------- leitura GLB
def _read(js, buf, idx):
    a = js['accessors'][idx]
    dt = np.dtype(_CT[a['componentType']]); n = _NC[a['type']]; count = a['count']
    if 'bufferView' not in a:
        return np.zeros((count, n), dt)
    bv = js['bufferViews'][a['bufferView']]
    start = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    size = dt.itemsize * n
    stride = bv.get('byteStride') or size
    if stride == size:
        return np.frombuffer(buf, dtype=dt, count=count * n, offset=start).reshape(count, n)
    raw = np.frombuffer(buf, dtype=np.uint8, count=(count - 1) * stride + size, offset=start)
    view = np.lib.stride_tricks.as_strided(raw, shape=(count, size), strides=(stride, 1))
    return view.copy().view(dt)


def _as_color(arr):
    if arr.dtype == np.uint8: return arr.astype(np.float32) / 255.0
    if arr.dtype == np.uint16: return arr.astype(np.float32) / 65535.0
    return arr.astype(np.float32)


def _node_matrix(n):
    if 'matrix' in n:
        return np.array(n['matrix'], np.float64).reshape(4, 4).T
    T = np.eye(4); R = np.eye(4); S = np.eye(4)
    if 'translation' in n: T[:3, 3] = n['translation']
    if 'scale' in n: S[0, 0], S[1, 1], S[2, 2] = n['scale']
    if 'rotation' in n:
        x, y, z, w = n['rotation']
        R[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return T @ R @ S


def _mesh_nodes(js):
    nodes = js.get('nodes', [])
    if js.get('scenes'):
        roots = js['scenes'][js.get('scene', 0)].get('nodes', [])
    else:
        kids = {c for n in nodes for c in n.get('children', [])}
        roots = [i for i in range(len(nodes)) if i not in kids]
    out = []
    def walk(i, parent):
        n = nodes[i]; m = parent @ _node_matrix(n)
        if 'mesh' in n: out.append((n['mesh'], m))
        for c in n.get('children', []): walk(c, m)
    for r in roots: walk(r, np.eye(4))
    if not out and js.get('meshes'):
        out = [(i, np.eye(4)) for i in range(len(js['meshes']))]
    return out


def _texture_colors(js, buf, prim, uv):
    """Amostra a textura baseColor nos vértices (para GLB com textura em vez de cor por vértice)."""
    try:
        from PIL import Image
        mat = js['materials'][prim['material']]['pbrMetallicRoughness']
        src = js['textures'][mat['baseColorTexture']['index']]['source']
        bv = js['bufferViews'][js['images'][src]['bufferView']]
        raw = bytes(buf[bv.get('byteOffset', 0): bv.get('byteOffset', 0) + bv['byteLength']])
        img = np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'), np.float32) / 255.0
        h, w = img.shape[:2]
        x = (np.mod(uv[:, 0], 1.0) * (w - 1)).astype(np.int32)
        y = (np.mod(uv[:, 1], 1.0) * (h - 1)).astype(np.int32)
        return img[y, x]
    except Exception:
        return None


def load_glb(path):
    data = Path(path).read_bytes()
    magic, ver, length = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF' or ver != 2 or length != len(data):
        raise ValueError('Não é um GLB 2.0')
    off, js, buf = 12, None, b''
    while off + 8 <= len(data):
        clen, ctype = struct.unpack_from('<I4s', data, off); off += 8
        chunk = memoryview(data)[off:off + clen]; off += clen
        if ctype == b'JSON': js = json.loads(bytes(chunk))
        elif ctype == b'BIN\x00': buf = chunk
    if js is None:
        raise ValueError('GLB sem JSON')
    V, F, C, base = [], [], [], 0
    for mi, M in _mesh_nodes(js):
        for prim in js['meshes'][mi].get('primitives', []):
            at = prim.get('attributes', {})
            if prim.get('mode', 4) != 4 or 'POSITION' not in at: continue
            pos = _read(js, buf, at['POSITION']).astype(np.float32, copy=False)
            pos = pos @ M[:3, :3].astype(np.float32).T + M[:3, 3].astype(np.float32)
            if 'indices' in prim:
                idx = _read(js, buf, prim['indices']).reshape(-1).astype(np.int64)
            else:
                idx = np.arange(len(pos), dtype=np.int64)
            idx = idx[:len(idx) // 3 * 3].reshape(-1, 3)
            if not np.isfinite(pos).all() or (idx.size and (idx.min() < 0 or idx.max() >= len(pos))): raise ValueError('Geometria inválida')
            if np.linalg.det(M[:3, :3]) < 0: idx = idx[:, [0, 2, 1]]
            col = None
            if 'COLOR_0' in at:
                col = _as_color(_read(js, buf, at['COLOR_0']))[:, :3]
            elif 'TEXCOORD_0' in at and 'material' in prim:
                col = _texture_colors(js, buf, prim, _read(js, buf, at['TEXCOORD_0']).astype(np.float32))
            if col is None:
                try:
                    fac = js['materials'][prim['material']]['pbrMetallicRoughness']['baseColorFactor'][:3]
                except (KeyError, IndexError, TypeError):
                    fac = [0.78, 0.78, 0.78]
                col = np.tile(np.array(fac, np.float32), (len(pos), 1))
            V.append(pos); F.append(idx + base); C.append(col); base += len(pos)
    if not V:
        raise ValueError('Modelo sem geometria')
    return Mesh(np.concatenate(V), np.concatenate(F), np.concatenate(C))


# --------------------------------------------------------------------------- escrita
def vertex_normals(v, f):
    # Lotes limitam os temporários, float32 é suficiente para a prévia/exportação.
    n = np.zeros((len(v), 3), np.float32)
    for start in range(0, len(f), 100000):
        ff = f[start:start+100000]; p = v[ff]
        fn = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        for k in range(3): np.add.at(n, ff[:, k], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return n


def _col_u8(m):
    c = m.c if m.c is not None else np.full((m.nv, 3), 0.78, np.float32)
    return np.clip(c * 255 + 0.5, 0, 255).astype(np.uint8)


def save_glb(path, m):
    blobs, views, accs = [], [], []
    def add(arr, target, ctype, typ, extra=None):
        raw = arr.tobytes(); off = sum(len(b) for b in blobs)
        blobs.append(raw + b'\0' * ((-len(raw)) % 4))
        views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(raw), 'target': target})
        a = {'bufferView': len(views) - 1, 'componentType': ctype, 'count': len(arr), 'type': typ}
        a.update(extra or {}); accs.append(a); return len(accs) - 1
    v = m.v.astype('<f4')
    pos = add(v, 34962, 5126, 'VEC3', {'min': v.min(0).tolist(), 'max': v.max(0).tolist()})
    nor = add(vertex_normals(m.v, m.f).astype('<f4'), 34962, 5126, 'VEC3')
    rgba = np.concatenate([_col_u8(m), np.full((m.nv, 1), 255, np.uint8)], axis=1)
    col = add(rgba, 34962, 5121, 'VEC4', {'normalized': True})
    idx = add(m.f.astype('<u2' if m.nv <= 65536 else '<u4').reshape(-1), 34963, 5123 if m.nv <= 65536 else 5125, 'SCALAR')
    binary = b''.join(blobs)
    js = {'asset': {'version': '2.0', 'generator': 'Forja3D'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
          'meshes': [{'primitives': [{'attributes': {'POSITION': pos, 'NORMAL': nor, 'COLOR_0': col}, 'indices': idx, 'material': 0, 'mode': 4}]}],
          'materials': [{'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0.0, 'roughnessFactor': 0.9}, 'doubleSided': True}],
          'buffers': [{'byteLength': len(binary)}], 'bufferViews': views, 'accessors': accs}
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * ((-len(j)) % 4)
    total = 12 + 8 + len(j) + 8 + len(binary)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<4sII', b'glTF', 2, total))
        fh.write(struct.pack('<I4s', len(j), b'JSON') + j)
        fh.write(struct.pack('<I4s', len(binary), b'BIN\0') + binary)


def save_obj(path, m):
    with open(path, 'wb') as fh:
        fh.write(b'# Forja3D\n')
        data = np.concatenate([m.v, _col_u8(m) / 255.0], axis=1)
        np.savetxt(fh, data, fmt='v %.6f %.6f %.6f %.4f %.4f %.4f')
        np.savetxt(fh, m.f + 1, fmt='f %d %d %d')


def save_ply(path, m):
    vd = np.zeros(m.nv, [('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('red', 'u1'), ('green', 'u1'), ('blue', 'u1')])
    vd['x'], vd['y'], vd['z'] = m.v[:, 0], m.v[:, 1], m.v[:, 2]
    c = _col_u8(m); vd['red'], vd['green'], vd['blue'] = c[:, 0], c[:, 1], c[:, 2]
    fd = np.zeros(m.nf, [('n', 'u1'), ('i', '<i4', (3,))]); fd['n'] = 3; fd['i'] = m.f
    head = ('ply\nformat binary_little_endian 1.0\ncomment Forja3D\n'
            f'element vertex {m.nv}\nproperty float x\nproperty float y\nproperty float z\n'
            'property uchar red\nproperty uchar green\nproperty uchar blue\n'
            f'element face {m.nf}\nproperty list uchar int vertex_indices\nend_header\n').encode()
    with open(path, 'wb') as fh:
        fh.write(head); fh.write(vd.tobytes()); fh.write(fd.tobytes())


def save_stl(path, m):
    p = m.v[m.f].astype(np.float32)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    rec = np.zeros(m.nf, [('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'] = n; rec['v'] = p
    with open(path, 'wb') as fh:
        fh.write(b'Forja3D'.ljust(80, b'\0')); fh.write(struct.pack('<I', m.nf)); fh.write(rec.tobytes())


SAVERS = {'GLB': save_glb, 'OBJ': save_obj, 'PLY': save_ply, 'STL': save_stl}


# --------------------------------------------------------------------------- limpeza / otimização
def _compact(v, f, c):
    used = np.unique(f)
    remap = np.full(len(v), -1, np.int64); remap[used] = np.arange(len(used))
    return Mesh(v[used], remap[f], None if c is None else c[used])


def _labels(nv, f):
    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        a = np.concatenate([f[:, 0], f[:, 1]]); b = np.concatenate([f[:, 1], f[:, 2]])
        g = coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(nv, nv))
        return connected_components(g, directed=False)[1]
    except ImportError:
        pass
    lab = np.arange(nv); f0, f1, f2 = f[:, 0], f[:, 1], f[:, 2]
    for _ in range(5000):
        m = np.minimum(np.minimum(lab[f0], lab[f1]), lab[f2])
        new = lab.copy()
        np.minimum.at(new, f0, m); np.minimum.at(new, f1, m); np.minimum.at(new, f2, m)
        new = new[new]
        if np.array_equal(new, lab): break
        lab = new
    return lab


def remove_floaters(m, keep_ratio=0.05):
    """Remove pedaços soltos menores que keep_ratio do maior pedaço (comum em saídas de imagem→3D)."""
    if m.nf == 0: return m
    _, comp = np.unique(_labels(m.nv, m.f), return_inverse=True)
    fc = comp[m.f[:, 0]]
    sizes = np.bincount(fc)
    keep = sizes >= sizes.max() * keep_ratio
    if keep.all(): return m
    return _compact(m.v, m.f[keep[fc]], m.c)


def place_on_ground(m):
    """Centraliza em X/Z e apoia o ponto mais baixo em Y=0 (assume Y para cima, padrão glTF)."""
    v = m.v.copy(); mn, mx = v.min(0), v.max(0)
    v[:, 0] -= (mn[0] + mx[0]) / 2; v[:, 2] -= (mn[2] + mx[2]) / 2; v[:, 1] -= mn[1]
    return Mesh(v, m.f, m.c)


def _cluster(m, g, mn, ext):
    q = np.floor((m.v - mn) / ext * (g - 1e-3)).astype(np.int64)
    key = (q[:, 0] * g + q[:, 1]) * g + q[:, 2]
    uniq, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv).astype(np.float64)
    nv = np.stack([np.bincount(inv, weights=m.v[:, i]) / cnt for i in range(3)], axis=1)
    nc = None if m.c is None else np.stack([np.bincount(inv, weights=m.c[:, i]) / cnt for i in range(3)], axis=1)
    f = inv[m.f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    if len(f):
        s = np.sort(f, axis=1); n = np.int64(len(uniq))
        _, first = np.unique((s[:, 0] * n + s[:, 1]) * n + s[:, 2], return_index=True)
        f = f[np.sort(first)]
    if not len(f): return None
    return _compact(nv, f, nc)


def decimate(m, target_faces):
    """Redução por agrupamento de vértices (rápida, só numpy). Boa para low-poly/jogos;
    para retopologia de verdade use Blender (Decimate / Quadriflow)."""
    if m.nf <= target_faces: return m
    mn = m.v.min(0).astype(np.float64); ext = float((m.v.max(0) - mn).max()) or 1.0
    lo, hi, best = 4, 2048, None
    for _ in range(10):
        mid = (lo + hi) // 2
        r = _cluster(m, mid, mn, ext)
        if r is not None and r.nf <= target_faces: best, lo = r, mid + 1
        else: hi = mid - 1
        if lo > hi: break
    return best or _cluster(m, 4, mn, ext) or m


# --------------------------------------------------------------------------- renderizador de prévia
class Cloud:
    def __init__(self, P, C, N, cull=False): self.P, self.C, self.N, self.cull = P, C, N, cull


def build_cloud(m, target=160000):
    """Amostragem limitada, distribuída por área; nunca altera a malha original."""
    v, f = m.v, m.f
    n = vertex_normals(v, f)
    c = m.c if m.c is not None else np.full((len(v), 3), 0.78, np.float32)
    rng = np.random.default_rng(42)
    # Parte dos vértices preserva contornos; amostras de superfície preenchem faces grandes.
    count = min(len(v), max(1, target // 2) if len(f) else target)
    ix = np.arange(len(v)) if count == len(v) else rng.choice(len(v), count, replace=False)
    P, C, N = v[ix], c[ix], n[ix]
    if len(f) and target > count:
        areas = np.empty(len(f), np.float32)
        for start in range(0, len(f), 100000):
            p = v[f[start:start+100000]]
            areas[start:start+len(p)] = np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        total = areas.sum(dtype=np.float64)
        if total > 0 and np.isfinite(total):
            faces = f[rng.choice(len(f), target-count, p=areas.astype(np.float64)/total)]
            uv = rng.random((len(faces),2), dtype=np.float32)
            uv = np.where(uv.sum(1,keepdims=True)>1, 1-uv, uv)
            w = np.column_stack((1-uv.sum(1), uv))
            def sample(a): return np.einsum('ij,ijk->ik', w, a[faces])
            P = np.concatenate((P,sample(v))); C = np.concatenate((C,sample(c))); N = np.concatenate((N,sample(n)))
    N /= np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
    mn,mx=v.min(0),v.max(0)
    P = (P-(mn+mx)/2)*(2.0/max(float((mx-mn).max()),1e-9))
    return Cloud(P.astype(np.float32), C.astype(np.float32), N.astype(np.float32), False)


def render(cloud, yaw, pitch, zoom, W, H, shade='Cor', step=1):
    """Z-buffer em numpy: pré-passe de profundidade com splat grande (fecha frestas e rejeita o que está atrás)
    + passe de cor. Retorna array (H,W,3) uint8."""
    W, H = max(int(W), 48), max(int(H), 48)
    top = np.array([26, 30, 32], np.float32); bot = np.array([14, 17, 18], np.float32)
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = np.broadcast_to(top * (1 - t) + bot * t, (H, W, 3)).astype(np.uint8).copy()
    if cloud is None: return img
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float32)
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]], np.float32)
    R = Rx @ Ry
    P, C, N = cloud.P[::step], cloud.C[::step], cloud.N[::step]
    p = P @ R.T; n = N @ R.T
    dist = 3.2; z = dist - p[:, 2]
    S = 0.42 * min(W, H) * zoom
    sx = (W / 2 + p[:, 0] * S * dist / z).astype(np.int32)
    sy_ = (H / 2 - p[:, 1] * S * dist / z).astype(np.int32)
    M_ = 5
    ok = (z > 0.3) & (sx >= M_) & (sx < W - M_) & (sy_ >= M_) & (sy_ < H - M_)
    if cloud.cull: ok &= n[:, 2] > -0.12
    if not ok.any(): return img
    sx, sy_, z, n, C = sx[ok], sy_[ok], z[ok], n[ok], C[ok]
    pix = sy_.astype(np.int64) * W + sx
    # Z-buffer por pixel, sem matrizes N x 64 nem repetição das cores.
    zb = np.full(H*W, np.inf, np.float32)
    np.minimum.at(zb, pix, z)
    nearest = np.flatnonzero(z == zb[pix]); ids = pix[nearest]
    if shade == 'Normais': col = n*0.5+0.5
    else:
        L = np.array([-0.35,0.55,0.75],np.float32); L /= np.linalg.norm(L)
        lit = np.clip(0.30+0.62*np.clip(n@L,0,1)+0.20*np.abs(n[:,2]),0,1.15)[:,None]
        col = (np.array([0.80,0.76,0.70],np.float32) if shade=='Argila' else C)*lit
    color = np.zeros((H*W,3),np.uint8); color[ids] = np.clip(col[nearest]*255,0,255).astype(np.uint8)
    depth = zb.reshape(H,W); color = color.reshape(H,W,3)
    # Expande em vizinhança pequena usando somente buffers da tela.
    best = depth.copy(); result = color.copy()
    density = len(pix)/max(np.count_nonzero(np.isfinite(zb)),1)
    radius = 1 if density > 2 else 2
    for dy in range(-radius,radius+1):
        for dx in range(-radius,radius+1):
            if dx==dy==0: continue
            src = (slice(max(0,-dy),min(H,H-dy)),slice(max(0,-dx),min(W,W-dx)))
            dst = (slice(max(0,dy),min(H,H+dy)),slice(max(0,dx),min(W,W+dx)))
            d = depth[src]+0.002*(dx*dx+dy*dy); mask = d < best[dst]
            best[dst][mask] = d[mask]; result[dst][mask] = color[src][mask]
    cov = np.isfinite(best); img[cov] = result[cov]
    # fechamento morfológico (5x5): fecha frestas de até ~4 px entre colunas de pontos sem engordar a silhueta
    def dil(a):
        b = a.copy(); b[1:] |= a[:-1]; b[:-1] |= a[1:]
        c = b.copy(); c[:, 1:] |= b[:, :-1]; c[:, :-1] |= b[:, 1:]
        return c
    closed = ~dil(dil(~dil(dil(cov))))
    todo = closed & ~cov
    todo[[0,-1],:] = False; todo[:,[0,-1]] = False
    for _ in range(4):
        ys, xs = np.nonzero(todo)
        if not len(ys): break
        acc = np.zeros((len(ys), 3), np.float32); cnt = np.zeros(len(ys), np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0: continue
                m = cov[ys + dy, xs + dx]
                acc += img[ys + dy, xs + dx] * m[:, None]; cnt += m
        f = cnt > 0
        img[ys[f], xs[f]] = (acc[f] / cnt[f][:, None]).astype(np.uint8)
        cov[ys[f], xs[f]] = True; todo[ys[f], xs[f]] = False
    return img


def render_image(cloud, yaw, pitch, zoom, W, H, shade='Cor', step=1):
    from PIL import Image
    return Image.fromarray(render(cloud, yaw, pitch, zoom, W, H, shade, step))
