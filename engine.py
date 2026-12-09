from pathlib import Path
import os, re, shutil, subprocess, json, struct, time, hashlib, threading, signal

PRESETS = {'Rascunho': 128, 'Equilibrado': 192, 'Detalhado': 256, 'Alta (320)': 320, 'Máxima (384)': 384}
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
BELOW_NORMAL = 0x00004000 if os.name == 'nt' else 0   # o PC continua usável enquanto gera
PCT = re.compile(r'(\d{1,3}(?:\.\d+)?)\s*%')


def find_engine():
    local = Path(os.environ.get('LOCALAPPDATA', str(Path.home())))
    cands = [Path(__file__).parent / 'motor' / 'modelado-cli.exe', local / 'Programs' / 'Modelado' / 'modelado-cli.exe']
    found = shutil.which('modelado-cli')
    if found: cands.append(Path(found))
    for p in cands:
        if p.is_file(): return str(p)
    return ''


def gpu_info():
    """Lê nome e VRAM da placa NVIDIA via nvidia-smi. None se não houver."""
    exe = shutil.which('nvidia-smi')
    if not exe:
        alt = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'nvidia-smi.exe'
        if alt.is_file(): exe = str(alt)
    if not exe: return None
    try:
        out = subprocess.run([exe, '--query-gpu=name,memory.total,memory.used', '--format=csv,noheader,nounits'],
                             capture_output=True, text=True, timeout=6, creationflags=NO_WINDOW).stdout.strip().splitlines()[0]
        name, total, used = [x.strip() for x in out.rsplit(',', 2)]
        return {'name': name, 'total': int(total), 'used': int(used)}
    except Exception:
        return None


def suggest_preset(info):
    if not info: return 'Equilibrado'
    free = info['total'] - info['used']
    if free < 3000: return 'Rascunho'
    if info['total'] >= 8000: return 'Detalhado'
    return 'Equilibrado'


def engine_help(exe):
    """Roda `modelado-cli --help` para conferir se a CLI é a que o app espera."""
    try:
        r = subprocess.run([str(exe), '--help'], capture_output=True, text=True, timeout=25, encoding='utf-8', errors='replace',
                           cwd=str(Path(exe).parent), creationflags=NO_WINDOW)
        return (r.stdout or '') + (r.stderr or '')
    except Exception as e:
        return f'Falha ao executar: {e}'


def kill_tree(proc):
    """Mata o processo e filhos (o motor pode abrir subprocessos)."""
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True, creationflags=NO_WINDOW)
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        try: proc.kill()
        except Exception: pass


def model_folder(exe, local):
    # A CLI já procura ao lado do executável e em LOCALAPPDATA. Não duplique pesos.
    local = Path(local)
    if local.is_dir() and any(local.rglob('*.onnx')):
        return local
    return None


def file_key(path, resolution, keep, exe=None, provider='auto'):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    stat = Path(exe).stat() if exe else None
    h.update(f'|v3|{resolution}|{int(keep)}|{provider}|{stat.st_size if stat else 0}|{stat.st_mtime_ns if stat else 0}'.encode())
    return h.hexdigest()[:20]


def command(exe, source, output, models, resolution, provider, keep=False, threshold=None, high=False):
    cmd = [str(exe), 'object', str(source), '-o', str(output), '--resolution', str(resolution), '--provider', provider,
            ]
    if models is not None: cmd.extend(['--models', str(models)])
    if provider == 'cpu-light':
        cmd[cmd.index('--provider') + 1] = 'cpu'; cmd.append('--light')
    if keep: cmd.append('--keep-background')
    if threshold is not None: cmd.extend(['--threshold', str(threshold)])
    if high: cmd.append('--high')
    return cmd


def glb_stats(path):
    with open(path, 'rb') as f:
        magic, version, length = struct.unpack('<4sII', f.read(12))
        if magic != b'glTF' or version != 2 or length != Path(path).stat().st_size: raise ValueError('GLB incompleto ou inválido')
        size, typ = struct.unpack('<I4s', f.read(8))
        if typ != b'JSON' or size > 32 * 1024 * 1024: raise ValueError('GLB sem metadados válidos')
        data = json.loads(f.read(size))
    verts = faces = 0
    acc = data.get('accessors', [])
    for mesh in data.get('meshes', []):
        for prim in mesh.get('primitives', []):
            if 'POSITION' not in prim.get('attributes', {}): continue
            v = acc[prim['attributes']['POSITION']]['count']; verts += v
            if prim.get('mode', 4) == 4: faces += (acc[prim['indices']]['count'] if 'indices' in prim else v) // 3
    if verts == 0: raise ValueError('Modelo sem geometria')
    return verts, faces


def run_job(exe, source, folder, models, resolution, provider, keep, emit, canceled, process_ref, timeout=1800, threshold=None, high=False):
    folder.mkdir(parents=True, exist_ok=True)
    if models is not None: models.mkdir(parents=True, exist_ok=True)
    output = folder / 'mesh.glb'
    # Automatic já tem fallback interno no Modelado; não execute CPU duas vezes.
    attempts = [provider] if provider in ('auto', 'cpu', 'cpu-light') else [provider, 'cpu']
    if provider == 'auto':
        info = gpu_info()
        if info and info['total'] - info['used'] < (3600 if resolution >= 320 or high else 2700):
            attempts = ['cpu']; emit('log', 'Pouca VRAM livre; usando CPU para evitar falha previsível.\n')
    overall = time.monotonic()
    for mode in attempts:
        if canceled.is_set(): raise InterruptedError('Cancelado')
        for f in (output, folder / 'preview.png'):
            if f.exists(): f.unlink()
        args = command(exe, source, output, models, resolution, mode, keep, threshold, high)
        emit('log', f'\nMotor: {mode} | grade {resolution}³\n')
        started = time.monotonic()
        proc = subprocess.Popen(args, cwd=str(Path(exe).parent), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding='utf-8', errors='replace', creationflags=NO_WINDOW | BELOW_NORMAL, start_new_session=(os.name != 'nt'))
        process_ref(proc)
        timed = {'hit': False}
        def on_timeout():
            timed['hit'] = True; kill_tree(proc)
        timer = threading.Timer(timeout, on_timeout); timer.daemon = True; timer.start()
        if canceled.is_set(): kill_tree(proc)
        last_decile = -1
        try:
            with (folder / 'motor.log').open('a', encoding='utf-8') as log:
                for line in proc.stdout:
                    log.write(line); log.flush()
                    m = PCT.search(line)
                    if m:
                        pct = min(100.0, float(m.group(1))); emit('progress', pct)
                        if int(pct // 10) != last_decile:      # barras de progresso não inundam o log
                            last_decile = int(pct // 10); emit('log', line.rstrip() + '\n')
                    else:
                        emit('log', line)
            code = proc.wait()
        finally:
            timer.cancel(); proc.stdout.close(); process_ref(None)
        if canceled.is_set(): raise InterruptedError('Cancelado')
        if timed['hit']:
            raise RuntimeError(f'Tempo limite de {max(1, timeout // 60)} min excedido. Tente uma qualidade menor.')
        if code == 0 and output.is_file():
            try: stats = glb_stats(output)
            except (ValueError, OSError, struct.error, KeyError, IndexError): pass
            else:
                return {'vertices': stats[0], 'faces': stats[1], 'provider': mode, 'seconds': round(time.monotonic() - overall, 1),
                        'resolution': resolution, 'name': source.stem, 'file': str(output)}
        if mode == 'dml' and len(attempts) > 1: emit('log', 'GPU não concluiu. Tentando CPU; confira o log.\n')
    raise RuntimeError('Motor não gerou um GLB válido. Veja motor.log e use "Testar motor" para conferir a CLI.')
