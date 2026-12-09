"""Windows GUI entry point; startup errors remain accessible without a console."""
import ctypes
import os
import sys
import traceback
from pathlib import Path
root=Path(os.environ["LOCALAPPDATA"])/"Forja3D"
root.mkdir(parents=True,exist_ok=True)
try:
    import msvcrt
    lock=(root/"desktop.lock").open("a+b")
    lock.seek(0)
    try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        ctypes.windll.user32.MessageBoxW(0,"O FORJA 3D já está aberto.","FORJA 3D",64)
        sys.exit(0)
    # pythonw does not supply console streams. Libraries that log can use this file.
    stream=(root/"desktop.log").open("w",encoding="utf8",buffering=1)
    sys.stdout=sys.stderr=stream
    import desktop
    desktop.main()
except Exception:
    path=root/"startup.log";path.write_text(traceback.format_exc(),encoding="utf8")
    ctypes.windll.user32.MessageBoxW(0,"Falha ao iniciar. Verifique o WebView2 Runtime. Detalhes em "+str(path),"FORJA 3D",16)
