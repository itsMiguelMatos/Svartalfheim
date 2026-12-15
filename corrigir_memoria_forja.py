from pathlib import Path
import shutil
import sys

root = Path(r'D:\Forja')
p = root / 'backend' / 'service.py'
old = "if psutil.virtual_memory().available<2.5*1024**3: raise MemoryError('Reserva de RAM de 2,5 GiB atingida; etapa interrompida')"
new = """if any(Path(str(arg)).name == 'hunyuan_run.py' for arg in args):
                        check_hunyuan_memory()
                    elif psutil.virtual_memory().available<2.5*1024**3: raise MemoryError('Reserva de RAM de 2,5 GiB atingida; etapa interrompida')"""
helper = '''def check_hunyuan_memory():
    # FORJA memory guard: Windows physical and commit limits.
    gib = 1024**3
    physical = psutil.virtual_memory().available
    if os.name != 'nt':
        if physical < 2.5*gib:
            raise MemoryError('Reserva de RAM atingida; etapa interrompida')
        return
    import ctypes
    from ctypes import wintypes
    class MemoryStatus(ctypes.Structure):
        _fields_ = [('length', wintypes.DWORD), ('load', wintypes.DWORD)] + [(name, ctypes.c_ulonglong) for name in ('total_phys','avail_phys','total_commit','avail_commit','total_virtual','avail_virtual','extended_virtual')]
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    query = ctypes.WinDLL('kernel32', use_last_error=True).GlobalMemoryStatusEx
    query.argtypes = [ctypes.POINTER(MemoryStatus)]
    query.restype = wintypes.BOOL
    if not query(ctypes.byref(status)):
        if physical < 2.5*gib:
            raise MemoryError('Consulta de memoria virtual falhou; reserva de RAM atingida')
        return
    if status.avail_commit < 3*gib:
        raise MemoryError('Reserva de memoria comprometivel de 3 GiB atingida; etapa interrompida')
    if physical < 1.5*gib:
        raise MemoryError('Reserva fisica de RAM de 1,5 GiB atingida; etapa interrompida')

'''

def patch(text):
    if 'def check_hunyuan_memory():' in text:
        return text
    if text.count(old) != 1 or text.count('class Service:') != 1:
        raise ValueError('Versao inesperada de service.py. Nenhuma alteracao feita.')
    result = text.replace(old, new).replace('class Service:', helper+'class Service:',1)
    compile(result, str(p), 'exec')
    return result

if __name__ == '__main__':
    try:
        source = p.read_text(encoding='utf-8-sig')
        result = patch(source)
        if result == source:
            print('Correcao ja aplicada.')
        else:
            backup = p.with_name('service.py.memoria.bak')
            if not backup.exists():
                shutil.copy2(p, backup)
            tmp = p.with_name('service.py.memoria.tmp')
            tmp.write_text(result, encoding='utf-8')
            tmp.replace(p)
            print('Correcao aplicada. Backup:', backup)
    except (OSError, ValueError, SyntaxError) as e:
        print('ERRO:', e, file=sys.stderr)
        sys.exit(1)
