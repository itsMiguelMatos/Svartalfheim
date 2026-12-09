"""prep.py — prepara a imagem antes de mandar pro motor.

Modelos imagem→3D (TripoSR e afins) funcionam melhor quando o personagem está centralizado,
inteiro, e ocupa ~85% de um quadro quadrado. Aqui fazemos esse enquadramento automaticamente.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageFilter


def _subject_mask(arr):
    """Retorna (máscara booleana do assunto | None, cor de fundo | None, tem_alpha)."""
    alpha = arr[..., 3]
    if alpha.min() < 250:
        return alpha > 16, None, True
    rgb = arr[..., :3].astype(np.int16)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, axis=0)
    if border.std(axis=0).max() > 22:        # fundo não é uniforme: não dá pra achar o assunto com segurança
        return None, None, False
    return np.abs(rgb - bg).sum(-1) > 48, bg.astype(np.uint8), False


def prepare(src, dst, size=768, margin=0.07, autocrop=True):
    """Salva um PNG quadrado em dst. Retorna dict com o que foi feito."""
    with Image.open(src) as source:
        original = source.size
        # Limita a resolução de análise; entrada final não passa de 768 px.
        source.draft('RGB', (1536,1536))
        im = ImageOps.exif_transpose(source)
        im.thumbnail((1536,1536), Image.Resampling.LANCZOS)
        im = im.convert('RGBA')
    info = {'cropped': False, 'original': original}
    if autocrop:
        mask, bg, has_alpha = _subject_mask(np.asarray(im))
        if mask is not None:
            m = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))
            box = m.getbbox()
            area = (box[2] - box[0]) * (box[3] - box[1]) if box else 0
            if box and area > 0.01 * im.width * im.height:
                w, h = box[2] - box[0], box[3] - box[1]
                side = int(max(w, h) * (1 + 2 * margin))
                cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
                left, top = cx - side // 2, cy - side // 2
                fill = (0, 0, 0, 0) if has_alpha else (*[int(x) for x in bg], 255)
                canvas = Image.new('RGBA', (side, side), fill)
                canvas.paste(im, (-left, -top))
                im = canvas; info['cropped'] = True
    if not info['cropped']:  # só deixa quadrado, sem recortar
        side = max(im.size)
        px = im.getpixel((0, 0))
        canvas = Image.new('RGBA', (side, side), px)
        canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        im = canvas
    if im.width != size:
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    im.save(dst)
    info['size'] = size
    return info
