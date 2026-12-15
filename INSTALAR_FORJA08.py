from pathlib import Path
import argparse,ast,shutil,datetime,sys
HERE=Path(__file__).resolve().parent

def once(s,a,b):
    if s.count(a)!=1:raise RuntimeError('Marcador ausente/duplicado: '+a[:100])
    return s.replace(a,b,1)
def plan(root):
    files={x:(root/x).read_text(encoding='utf-8-sig') for x in ('backend/service.py','desktop/index.html','desktop/app.js')}
    s=files['backend/service.py'];h=files['desktop/index.html'];j=files['desktop/app.js']
    if 'from . import production' not in s:
        s=once(s,'from .agent import proposal, region, operation','from .agent import proposal, region, operation\nfrom . import production')
        s=once(s,"        if method=='list':",'''        if method in ('regional','regional_apply','project_color','rig_visual','split_layers','polish_region','production_status'):
            with self.lock:return production.dispatch(self,method,a)
        if method=='candidate_mesh08':return production.candidate_mesh(self,a)
        if method=='candidate_list08':return production.candidate_list(self,a)
        if method=='candidate_reference08':return production.candidate_reference(self,a)
        if method=='list':''')
    if 'id="production"' not in h:
        h=once(h,'</div></aside></main>','</div>'+ (HERE/'production_ui.html').read_text(encoding='utf-8')+'</aside></main>')
        h=h.replace('id="blenderPath" readonly','id="blenderPath"').replace('id="modeladoPath" readonly','id="modeladoPath"').replace('0.6 DEV','0.8 EXP')
    if 'const originalEvent08=' not in j:
        j=once(j,"action('saveConfig',async()=>{await rpc('set_config',{key:'model',value:$('modelName').value});", "action('saveConfig',async()=>{for(const [key,id] of [['blender','blenderPath'],['modelado','modeladoPath']]){const value=$(id).value.trim().replace(/^\"|\"$/g,'');if(value)await rpc('set_config',{key,value});}await rpc('set_config',{key:'model',value:$('modelName').value});")
        j=once(j,'async function init(){',(HERE/'production_ui.js').read_text(encoding='utf-8')+'\nasync function init(){')
        j=once(j,'const ticket=++loadTicket;clearSelection();','const ticket=++loadTicket;restore08();resetClay08();clearSelection();')
        j=once(j,'await refs();await loadModel();showLocks();','await refs();await loadModel();showLocks();await candidates08();components08();')
        j=j.replace("if(!e.shiftKey||!model)return;","if(!e.shiftKey||!model||candidateView08)return;")
        j=once(j,"async function edit(op,sel=selection,rev=state?.current){","async function edit(op,sel=selection,rev=state?.current){if(candidateView08)throw Error('Volte à malha original');")
        j=once(j,"'unlock','export'", "'unlock','export','candidate08','preview08','apply08','polish08','layers08','color08','rig08','clay08'")
    files.update({'backend/service.py':s,'desktop/index.html':h,'desktop/app.js':j})
    for n in ('production.py','production_blender.py','ref_image.py'):files['backend/'+n]=(HERE/n).read_text(encoding='utf-8')
    for n,v in files.items():
        if n.endswith('.py'):ast.parse(v,filename=n)
    return files

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(r'D:\Forja'));p.add_argument('--check',action='store_true');a=p.parse_args();root=a.root.resolve();files=plan(root)
    if a.check:print('Marcadores e sintaxe Python OK; nenhum arquivo alterado.');return
    backup=root/'patch_backups'/('production08_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'));backup.mkdir(parents=True);done=[]
    try:
        for name,content in files.items():
            dest=root/name;old=backup/name
            if dest.exists():old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,old)
            tmp=dest.with_suffix(dest.suffix+'.tmp08');tmp.write_text(content,encoding='utf-8');tmp.replace(dest);done.append(name)
    except Exception:
        for name in done:
            dest=root/name;old=backup/name
            if old.exists():shutil.copy2(old,dest)
            else:dest.unlink(missing_ok=True)
        raise
    print('FORJA 0.8 instalado. Backup:',backup);print('Abra com runtime\\Scripts\\python.exe desktop.py; não use o EXE antigo.')
if __name__=='__main__':
    try:main()
    except Exception as e:print('ERRO:',e,file=sys.stderr);sys.exit(1)
