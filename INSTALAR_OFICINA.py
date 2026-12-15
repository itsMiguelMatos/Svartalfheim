"""Non-destructive patch for FORJA 0.6; use the existing runtime."""
from pathlib import Path
import argparse, shutil, sys, datetime, ast

BRANCH='''            if method=='workshop':
                source=self.current(p)
                cfg=self.cfg(); exe=Path(cfg.get('blender') or shutil.which('blender') or '__missing__')
                if not exe.is_file():raise ValueError('Configure blender.exe em Motores (Blender 4.2+)')
                script=self.assets/'backend'/'forja_workshop.py'
                if not script.is_file():raise ValueError('Instale a oficina e abra pelo desktop.py atualizado')
                d=self.folder(p)/'workshop'/uuid.uuid4().hex;d.mkdir(parents=True)
                dest=d/'Atelie.blend';log=d/'blender.log'
                with log.open('wb') as f:
                    proc=subprocess.Popen([str(exe),'--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(script),'--',str(source),str(dest)],cwd=d,stdout=f,stderr=subprocess.STDOUT)
                self.emit('log',f'Oficina Blender iniciada (PID {proc.pid}); arquivo: {dest}; log: {log}',project=p)
                return {'path':str(dest),'log':str(log)}
'''
HTML='<button id="workshop" title="Abre uma cópia da revisão atual no Blender">Abrir oficina no Blender…</button>'
JS="action('workshop',async()=>{requireProject();if(!state?.current)throw Error('Selecione uma revisão com malha');if(busy)throw Error('Aguarde a operação atual');const r=await rpc('workshop',{project});toast('Blender iniciado. Oficina: '+r.path);});\n"

def once(s,old,new):
    if s.count(old)!=1:raise RuntimeError('Marcador da versão 0.6 não encontrado de forma única: '+old[:100])
    return s.replace(old,new,1)

def plan(root):
    src=Path(__file__).with_name('forja_workshop.py');files={}
    for path in ('backend/service.py','desktop/index.html','desktop/app.js'):
        p=root/path
        if not p.is_file():raise FileNotFoundError(p)
        files[path]=p.read_text(encoding='utf-8-sig')
    s=files['backend/service.py'];h=files['desktop/index.html'];j=files['desktop/app.js']
    if "if method=='workshop':" not in s:s=once(s,"            if method=='export':\n",BRANCH+"            if method=='export':\n")
    if 'id="workshop"' not in h:h=once(h,'<button id="export">Exportar revisão…</button>','<button id="export">Exportar revisão…</button>'+HTML)
    if "action('workshop'," not in j:j=once(j,"async function init(){",JS+"async function init(){")
    if "'unlock','export','workshop'" not in j:j=once(j,"'unlock','export'","'unlock','export','workshop'")
    ast.parse(s);addon=src.read_text(encoding='utf-8');ast.parse(addon)
    return {'backend/service.py':s,'desktop/index.html':h,'desktop/app.js':j,'backend/forja_workshop.py':addon}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=Path(r'D:\Forja'));ap.add_argument('--check',action='store_true');a=ap.parse_args();root=a.root.resolve();updates=plan(root)
    if a.check:print('Compatibilidade dos arquivos verificada; nenhum arquivo alterado.');return
    backup=root/'patch_backups'/('oficina_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'));backup.mkdir(parents=True)
    written=[]
    try:
        for path,content in updates.items():
            target=root/path;old=backup/path
            if target.exists():old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,old)
            temp=target.with_name(target.name+'.oficina.tmp');temp.write_text(content,encoding='utf-8');temp.replace(target);written.append(path)
    except Exception:
        for path in written:
            target=root/path;old=backup/path
            if old.exists():shutil.copy2(old,target)
            else:target.unlink(missing_ok=True)
        raise
    print('Oficina instalada. Backup:',backup);print('Abra pelo desktop.py; o executável antigo não contém a atualização.')
if __name__=='__main__':
    try:main()
    except Exception as e:print('ERRO:',e,file=sys.stderr);sys.exit(1)
