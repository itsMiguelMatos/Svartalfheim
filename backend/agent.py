import json, urllib.request, base64, math
from pathlib import Path
SCHEMA={'type':'object','properties':{'message':{'type':'string'},'operation':{'type':'string','enum':['none','scale','translate','material']},'axis':{'type':'string','enum':['x','y','z','all']},'factor':{'type':'number'},'delta':{'type':'number'},'color':{'type':'string'},'metallic':{'type':'number'},'roughness':{'type':'number'}},'required':['message','operation','axis','factor','delta','color','metallic','roughness'],'additionalProperties':False}
def call(endpoint, data, timeout=600):
    req=urllib.request.Request('http://127.0.0.1:11434/api/'+endpoint,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.load(r)
def proposal(model, prompt, selection, references, screenshot=None):
    if not isinstance(model,str) or not 1<=len(model)<=200: raise ValueError('Modelo inválido')
    caps=call('show',{'model':model},30).get('capabilities',[])
    msg={'role':'user','content':f'Instrução: {prompt}\nRegião selecionada no espaço glTF: {selection}. As imagens, se presentes, são referências fornecidas pelo usuário e o último render atual. Não invente vistas nem precisão.'}
    if 'vision' in caps:
        from PIL import Image
        from io import BytesIO
        images=[]
        for p in references:
            with Image.open(p) as im:
                im.thumbnail((640,640)); b=BytesIO(); im.convert('RGB').save(b,format='JPEG',quality=85); images.append(base64.b64encode(b.getvalue()).decode())
        if screenshot: images.append(screenshot)
        if images: msg['images']=images
    result=call('chat',{'model':model,'messages':[{'role':'system','content':'Você é um assistente de edição 3D. Proponha apenas uma operação dentro da região selecionada. x largura, y altura, z profundidade. Scale 0.7–1.4, translate em unidades da cena, material RGB hex. Se não houver região ou não for seguro, operation none. Não diga que executou. Responda em português.'},msg],'format':SCHEMA,'stream':False,'keep_alive':0,'options':{'num_gpu':0,'num_ctx':4096,'temperature':0.15}})
    data=json.loads(result['message']['content']); return {'vision':'vision' in caps,'proposal':data}
def finite(x,lo,hi):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not lo<=x<=hi: raise ValueError('Parâmetro fora do limite')
    return float(x)
def region(r):
    if not isinstance(r,dict) or not isinstance(r.get('center'),list) or len(r['center'])!=3: raise ValueError('Selecione uma região na malha')
    return {'center':[finite(x,-100000,100000) for x in r['center']], 'radius':finite(r.get('radius'),0.000001,100000)}
def operation(d):
    import re
    op=d.get('operation'); axis=d.get('axis','all')
    if op not in ('scale','translate','material') or axis not in ('x','y','z','all'): raise ValueError('Operação não permitida')
    res={'operation':op,'axis':axis}
    if op=='scale': res['factor']=finite(d.get('factor'),.7,1.4)
    if op=='translate': res['delta']=finite(d.get('delta'),-0.5,0.5)
    if op=='material':
        color=d.get('color','');
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',color): raise ValueError('Cor inválida')
        res.update(color=color,metallic=finite(d.get('metallic'),0,1),roughness=finite(d.get('roughness'),0,1))
    return res
