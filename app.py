import os
# Evita disputar todos os núcleos com o Modelado durante a prévia.
for _var in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import os, re, sys, json, threading, queue, shutil, subprocess, webbrowser, uuid, time
from PIL import Image, ImageTk, ImageOps
import engine, mesh as M, prep, quality
from engine import PRESETS

ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'projetos'; MODELS = ROOT / 'modelos'; CONFIG = ROOT / 'config.json'
WORK.mkdir(exist_ok=True)
BG = '#171a1b'; PANEL = '#212526'; TEXT = '#e8e5dc'; MUTED = '#a9b0aa'; ACCENT = '#d2b98c'; VIEW_BG = '#101314'
TARGETS = {'Original': 0, '100 mil tri': 100_000, '50 mil tri': 50_000, '20 mil tri': 20_000, '10 mil tri': 10_000, '5 mil tri': 5_000}
PROVIDERS = {'Automático': 'auto', 'GPU (DirectML)': 'dml', 'CPU': 'cpu', 'CPU econômica (INT8)': 'cpu-light'}


def open_path(p):
    p = str(p)
    if os.name == 'nt': os.startfile(p)
    else: subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', p])


class Viewer(tk.Canvas):
    """Viewport 3D interativa (render por software, funciona em qualquer PC): arraste = girar, roda = zoom, duplo clique = resetar."""
    def __init__(self, master):
        super().__init__(master, bg=VIEW_BG, highlightthickness=0, cursor='fleur')
        self.cloud = None; self.shade = 'Cor'; self.spin = False
        self.yaw, self.pitch, self.zoom = 0.6, 0.15, 1.0
        self.photo = None; self.last = None; self.full_job = None; self.last_draw = 0.0
        self.paused = False; self.spin_job = None; self.resize_job = None; self.request_id = 0
        self.pending = None; self.rendering = False; self.results = queue.Queue()
        self.after(25, self._receive)
        self.img_id = self.create_image(0, 0, anchor='nw')
        self.txt = self.create_text(10, 10, fill=MUTED, font=('Segoe UI', 13), justify='center', text='')
        self.create_text(10, 10, anchor='nw', fill='#5d6662', font=('Segoe UI', 9), text='', tags='hint')
        self.bind('<Configure>', lambda e: self._later_full())
        self.bind('<ButtonPress-1>', self._press); self.bind('<B1-Motion>', self._drag); self.bind('<ButtonRelease-1>', self._release)
        self.bind('<MouseWheel>', lambda e: self._zoom(1.1 if e.delta > 0 else 1 / 1.1))
        self.bind('<Button-4>', lambda e: self._zoom(1.1)); self.bind('<Button-5>', lambda e: self._zoom(1 / 1.1))
        self.bind('<Double-Button-1>', lambda e: self.reset())

    def message(self, text):
        self.cloud = None; self.itemconfig(self.txt, text=text); self.draw()

    def set_cloud(self, cloud, keep_view=False):
        self.cloud = cloud; self.itemconfig(self.txt, text='')
        if not keep_view: self.yaw, self.pitch, self.zoom = 0.6, 0.15, 1.0
        self.draw()

    def reset(self):
        self.yaw, self.pitch, self.zoom = 0.6, 0.15, 1.0; self.draw()

    def draw(self, fast=False):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60: return
        self.coords(self.txt,w//2,h//2); self.tag_raise(self.txt); self.tag_raise('hint')
        if self.paused: return
        self.request_id += 1
        scale = min(1.0, (420 if fast else 900)/max(w,h))
        step = max(1, (len(self.cloud.P)+39999)//40000) if fast and self.cloud else 1
        self.pending = (self.request_id,self.cloud,self.yaw,self.pitch,self.zoom,w,h,self.shade,step,scale)
        self.last_draw = time.monotonic(); self._launch()

    def _launch(self):
        if self.rendering or not self.pending or self.paused: return
        req = self.pending; self.pending = None; self.rendering = True
        def work():
            ident,cloud,yaw,pitch,zoom,w,h,shade,step,scale = req
            try:
                img = M.render_image(cloud,yaw,pitch,zoom,max(48,int(w*scale)),max(48,int(h*scale)),shade,step)
                if img.size != (w,h): img = img.resize((w,h),Image.Resampling.BILINEAR)
                self.results.put((ident,img,None))
            except Exception as e: self.results.put((ident,None,str(e)))
        threading.Thread(target=work,daemon=True).start()

    def _receive(self):
        try:
            ident,img,err = self.results.get_nowait(); self.rendering = False
            if not self.paused and ident == self.request_id:
                if img is not None:
                    self.photo = ImageTk.PhotoImage(img); self.itemconfig(self.img_id,image=self.photo)
                    self.itemconfig('hint',text='arraste: girar · roda: zoom · duplo clique: resetar' if self.cloud else '')
                elif err: self.itemconfig(self.txt,text='Prévia indisponível: '+err)
            self._launch()
        except queue.Empty: pass
        self.after(25,self._receive)

    def set_paused(self,on):
        self.paused = on; self.pending = None; self.request_id += 1
        if not on: self.draw()

    def _later_full(self):
        if self.full_job: self.after_cancel(self.full_job)
        def finish():
            self.full_job = None; self.draw()
        self.full_job = self.after(180,finish)

    def _press(self, e): self.last = (e.x, e.y)

    def _drag(self, e):
        if not self.last or not self.cloud: return
        dx, dy = e.x - self.last[0], e.y - self.last[1]; self.last = (e.x, e.y)
        self.yaw += dx * 0.01; self.pitch = max(-1.5, min(1.5, self.pitch + dy * 0.01))
        if time.monotonic() - self.last_draw > 0.03: self.draw(fast=True)
        self._later_full()

    def _release(self, e): self.last = None; self._later_full()

    def _zoom(self, f):
        self.zoom = max(0.4, min(4.0, self.zoom * f)); self.draw(fast=True); self._later_full()

    def set_spin(self, on):
        self.spin = on
        if self.spin_job is not None: self.after_cancel(self.spin_job); self.spin_job = None
        if on: self._tick()
        else: self._later_full()

    def _tick(self):
        if not self.spin: return
        if self.cloud is not None and not self.last and not self.paused and not self.rendering:
            self.yaw += 0.04; self.draw(fast=True)
        self.spin_job = self.after(65, self._tick)


class Studio(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('FORJA / 3D — Oficina de personagens'); self.geometry('1280x860'); self.minsize(1120, 780); self.configure(bg=BG)
        self.busy = False; self.exporting = False; self.load_seq = 0; self.load_request = None; self.loading = False; self.events = queue.Queue(); self.stop = threading.Event(); self.proc = None; self.lock = threading.Lock()
        self.files = []; self.active = None; self.meta = {}; self.mesh = None; self.history = []; self.images = {}
        try: s = json.loads(CONFIG.read_text(encoding='utf-8'))
        except (OSError, ValueError): s = {}
        self.exe = tk.StringVar(value=s.get('engine') or engine.find_engine())
        self.preset = tk.StringVar(value=s.get('preset', 'Equilibrado')); self.provider = tk.StringVar(value=s.get('provider', 'Automático'))
        self.keep = tk.BooleanVar(value=s.get('keep', False)); self.autocrop = tk.BooleanVar(value=s.get('autocrop', True))
        self.clean = tk.BooleanVar(value=s.get('clean', True)); self.ground = tk.BooleanVar(value=s.get('ground', True))
        self.target = tk.StringVar(value=s.get('target', 'Original')); self.fmt = tk.StringVar(value=s.get('fmt', 'GLB'))
        self.fidelity = tk.BooleanVar(value=s.get('fidelity', True)); self.use_ollama = tk.BooleanVar(value=s.get('ollama', True)); self.ollama_model = tk.StringVar(value=s.get('ollama_model','')); self.notes = s.get('notes','Preserve a anatomia, silhueta, armadura, capa e acessórios.'); self.crops = {}
        self.name = tk.StringVar(value='Novo lutador'); self.status = tk.StringVar(value='Pronto para importar referências')
        self.stats = tk.StringVar(value='Nenhuma malha selecionada'); self.hw = tk.StringVar(value='Detectando placa de vídeo…')
        self.shade = tk.StringVar(value='Cor'); self.spin = tk.BooleanVar(value=False)
        self._style(); self.build(); self.refresh()
        threading.Thread(target=lambda: self.events.put(('hw', engine.gpu_info())), daemon=True).start()
        self.after(80, self.poll); self.protocol('WM_DELETE_WINDOW', self.close)

    # ------------------------------------------------------------------ UI
    def _style(self):
        st = ttk.Style(self); st.theme_use('clam')
        st.configure('TCombobox', fieldbackground=PANEL, background=PANEL, foreground=TEXT, arrowcolor=TEXT)
        st.configure('TProgressbar', background=ACCENT, troughcolor=BG, bordercolor=PANEL)

    def label(self, p, t='', size=10, fg=TEXT, **kw): return tk.Label(p, text=t, bg=p.cget('bg'), fg=fg, font=('Segoe UI', size), **kw)

    def button(self, p, t, cmd, primary=False, small=False):
        return tk.Button(p, text=t, command=cmd, bg=ACCENT if primary else '#303637', fg=BG if primary else TEXT, activebackground='#b9a47e',
                         activeforeground=BG, relief='flat', bd=0, padx=8 if small else 13, pady=5 if small else 8,
                         font=('Segoe UI', 9 if small else 10, 'bold' if primary else 'normal'), cursor='hand2')

    def check(self, p, t, var, cmd=None):
        return tk.Checkbutton(p, text=t, variable=var, command=cmd, bg=PANEL, fg=TEXT, selectcolor=BG, activebackground=PANEL,
                              activeforeground=TEXT, anchor='w', wraplength=230, justify='left')

    def section(self, p, t): self.label(p, t, 9, ACCENT).pack(anchor='w', pady=(12, 4))

    def combo(self, p, var, values, cmd=None):
        c = ttk.Combobox(p, textvariable=var, values=values, state='readonly'); c.pack(fill='x')
        if cmd: c.bind('<<ComboboxSelected>>', lambda e: cmd())
        return c

    def build(self):
        top = tk.Frame(self, bg=BG); top.pack(fill='x', padx=24, pady=(16, 10))
        self.label(top, 'F O R J A   /   3 D', 22).pack(side='left')
        self.label(top, 'OFICINA DE PERSONAGENS     •     LOCAL / V0.4', 10, MUTED).pack(side='right')
        main = tk.Frame(self, bg=BG); main.pack(fill='both', expand=True, padx=24)
        main.grid_columnconfigure(1, weight=1); main.grid_rowconfigure(0, weight=1)

        left = tk.Frame(main, bg=PANEL, padx=14, pady=10, width=268); left.grid(row=0, column=0, sticky='ns', padx=(0, 12)); left.pack_propagate(False)
        self.label(left, '01  /  Referências', 15).pack(anchor='w')
        row = tk.Frame(left, bg=PANEL); row.pack(fill='x', pady=(8, 6))
        self.button(row, 'Importar imagens', self.pick, True).pack(side='left', fill='x', expand=True)
        self.button(row, 'Limpar', self.clear_files, small=True).pack(side='left', padx=(5, 0), ipady=2)
        self.qlist = tk.Listbox(left, bg=BG, fg=TEXT, selectbackground='#6b5b43', relief='flat', highlightthickness=0, height=4, font=('Segoe UI', 9), exportselection=False)
        self.qlist.pack(fill='x'); self.qlist.bind('<<ListboxSelect>>', self.on_pick_file)
        thumb = tk.Frame(left, bg=BG, height=118); thumb.pack(fill='x', pady=(6, 0)); thumb.pack_propagate(False)
        self.thumb = tk.Label(thumb, bg=BG, fg=MUTED, text='PNG / JPG / WEBP\nCorpo inteiro, pose neutra\n(várias de uma vez = fila)'); self.thumb.pack(fill='both', expand=True)
        self.section(left, 'NOME DO PROJETO (imagem única)')
        tk.Entry(left, textvariable=self.name, bg=BG, fg=TEXT, insertbackground=TEXT, relief='flat', font=('Segoe UI', 11)).pack(fill='x', ipady=5)
        self.check(left, 'Enquadrar automaticamente (centraliza e recorta o personagem)', self.autocrop).pack(anchor='w', pady=(8, 0))
        self.section(left, 'QUALIDADE DA MALHA'); self.combo(left, self.preset, list(PRESETS))
        self.label(left, '', 8, MUTED, textvariable=self.hw, wraplength=235, justify='left').pack(anchor='w', pady=3)
        self.section(left, 'PROCESSAMENTO'); self.combo(left, self.provider, list(PROVIDERS))
        self.check(left, 'Manter fundo (se necessário)', self.keep).pack(anchor='w', pady=4)
        self.go = self.button(left, 'GERAR MODELO 3D', self.generate, True); self.go.pack(fill='x', pady=(8, 4))
        self.cancel = self.button(left, 'Cancelar', self.cancel_job); self.cancel.pack(fill='x'); self.cancel.config(state='disabled')

        center = tk.Frame(main, bg=PANEL, padx=14, pady=10); center.grid(row=0, column=1, sticky='nsew', padx=(0, 12))
        self.label(center, '02  /  Bancada', 15).pack(anchor='w')
        bar = tk.Frame(center, bg=PANEL); bar.pack(fill='x', pady=(2, 6))
        self.label(bar, 'VIEWPORT 3D INTERATIVA', 9, MUTED).pack(side='left')
        self.button(top, 'Fidelidade / Ollama', self.quality_dialog, small=True).pack(side='left', padx=18)
        self.button(bar, 'Resetar vista', lambda: self.viewer.reset(), small=True).pack(side='right')
        tk.Checkbutton(bar, text='Girar', variable=self.spin, command=lambda: self.viewer.set_spin(self.spin.get()), bg=PANEL, fg=TEXT, selectcolor=BG,
                       activebackground=PANEL, activeforeground=TEXT).pack(side='right', padx=8)
        cb = ttk.Combobox(bar, textvariable=self.shade, values=['Cor', 'Argila', 'Normais'], state='readonly', width=9); cb.pack(side='right')
        cb.bind('<<ComboboxSelected>>', lambda e: self.set_shade())
        self.viewer = Viewer(center); self.viewer.pack(fill='both', expand=True)
        self.viewer.message('Importe uma referência e gere a primeira malha.\n\nO resultado aparece aqui, em 3D.')
        self.label(center, '', 10, ACCENT, textvariable=self.stats).pack(anchor='w', pady=(8, 0))
        act = tk.Frame(center, bg=PANEL); act.pack(fill='x', pady=6)
        for t, c in [('Abrir no Blender/Modelado', self.open3d), ('Pasta do projeto', self.open_folder)]: self.button(act, t, c, small=True).pack(side='left', padx=(0, 5))
        self.button(act, 'Avaliação', self.show_review, small=True).pack(side='left')
        self.pbar = ttk.Progressbar(center, mode='determinate', maximum=100); self.pbar.pack(fill='x', pady=4)
        self.label(center, '', 10, MUTED, textvariable=self.status, wraplength=560, justify='left').pack(anchor='w')

        right = tk.Frame(main, bg=PANEL, padx=12, pady=10, width=282); right.grid(row=0, column=2, sticky='ns'); right.pack_propagate(False)
        self.label(right, '03  /  Arquivo', 15).pack(anchor='w')
        self.hist = tk.Listbox(right, bg=BG, fg=TEXT, selectbackground='#6b5b43', relief='flat', highlightthickness=0, font=('Segoe UI', 10), height=6, exportselection=False)
        self.hist.pack(fill='x', pady=(6, 0)); self.hist.bind('<<ListboxSelect>>', self.select_history)
        self.section(right, 'OTIMIZAR E EXPORTAR')
        self.check(right, 'Remover fragmentos soltos', self.clean).pack(anchor='w')
        self.check(right, 'Centralizar e apoiar no chão', self.ground).pack(anchor='w')
        self.label(right, 'Triângulos (low-poly p/ jogo)', 9, MUTED).pack(anchor='w', pady=(6, 2)); self.combo(right, self.target, list(TARGETS))
        self.label(right, 'Formato', 9, MUTED).pack(anchor='w', pady=(6, 2)); self.combo(right, self.fmt, list(M.SAVERS))
        self.export_btn = self.button(right, 'Otimizar e exportar…', self.export, True); self.export_btn.pack(fill='x', pady=(8, 0))
        self.button(right, 'Salvar GLB original', self.export_original, small=True).pack(fill='x', pady=(4,0))
        self.label(right, 'Exportação otimizada usa cor por vértice; o GLB original mantém materiais e UV.', 8, MUTED, wraplength=245, justify='left').pack(anchor='w',pady=(3,0))
        self.section(right, 'MOTOR LOCAL')
        er = tk.Frame(right, bg=PANEL); er.pack(fill='x')
        for t, c in [('Localizar', self.pick_engine), ('Baixar', lambda: webbrowser.open('https://github.com/alegauss/modelado/releases/latest')), ('Testar', self.test_engine)]:
            self.button(er, t, c, small=True).pack(side='left', expand=True, fill='x', padx=2)
        self.section(right, 'LOG')
        self.log = tk.Text(right, bg=BG, fg=MUTED, relief='flat', height=8, font=('Consolas', 9), wrap='word'); self.log.pack(fill='both', expand=True); self.log.config(state='disabled')
        self.label(self, 'FORJA  •  Sem API paga / tudo roda e fica armazenado nesta pasta', 9, MUTED).pack(anchor='w', padx=24, pady=10)

    # ------------------------------------------------------------------ referências
    def quality_dialog(self):
        if self.busy or self.exporting: return
        w=tk.Toplevel(self); w.title('Direção artística / Fidelidade'); w.configure(bg=PANEL); w.geometry('610x510'); w.transient(self)
        w.grab_set()
        body=tk.Frame(w,bg=PANEL,padx=18,pady=14); body.pack(fill='both',expand=True)
        self.label(body,'RECONSTRUÇÃO COM REVISÃO VISUAL',15).pack(anchor='w')
        self.label(body,'Gera três malhas com densidades diferentes. Ollama analisa a referência e compara quatro vistas de cada resultado. Não inventa uma nova geometria.',10,MUTED,wraplength=560,justify='left').pack(anchor='w',pady=8)
        self.check(body,'Ativar modo fidelidade (3 tentativas)',self.fidelity).pack(anchor='w')
        self.check(body,'Usar Ollama visual local (CPU)',self.use_ollama).pack(anchor='w')
        self.label(body,'Modelo visual instalado (vazio = detectar automaticamente)',9,MUTED).pack(anchor='w',pady=(8,2))
        tk.Entry(body,textvariable=self.ollama_model,bg=BG,fg=TEXT,insertbackground=TEXT,relief='flat').pack(fill='x',ipady=5)
        line=tk.Frame(body,bg=PANEL); line.pack(fill='x',pady=6)
        model_status=tk.StringVar(value='Nenhum modelo será baixado automaticamente.')
        def detect():
            model_status.set('Consultando Ollama local…')
            def work():
                try:
                    names=quality.vision_models(); result=', '.join(names) if names else 'Sem modelo visual. CMD: ollama pull qwen2.5vl:3b'
                except Exception as e: result='Ollama indisponível: '+str(e)
                self.events.put(('vision_result',(w,model_status,result)))
            threading.Thread(target=work,daemon=True).start()
        self.button(line,'Detectar modelos',detect,small=True).pack(side='left')
        self.label(body,'',9,MUTED,textvariable=model_status,wraplength=550,justify='left').pack(anchor='w')
        self.label(body,'Instruções de fidelidade (não são edição livre de malha)',10,ACCENT).pack(anchor='w',pady=(10,3))
        notes=tk.Text(body,height=5,bg=BG,fg=TEXT,insertbackground=TEXT,relief='flat',wrap='word'); notes.pack(fill='x'); notes.insert('1.0',self.notes)
        self.label(body,'Referência: recorte o personagem inteiro, incluindo arma e capa. O motor remove o fundo depois.',9,MUTED,wraplength=550,justify='left').pack(anchor='w',pady=(8,2))
        row=tk.Frame(body,bg=PANEL); row.pack(fill='x',pady=7)
        self.button(row,'Recortar imagem selecionada',lambda:self.crop_dialog(w),small=True).pack(side='left')
        def save():
            self.notes=notes.get('1.0','end-1c')[:1500]; self.save_settings(); self.status.set('Modo fidelidade ativo' if self.fidelity.get() else 'Modo padrão ativo'); w.destroy()
        self.button(row,'Aplicar',save,True).pack(side='right'); w.protocol('WM_DELETE_WINDOW',save)

    def on_vision_result(self,r):
        w,var,result=r
        if w.winfo_exists(): var.set(result)

    def crop_dialog(self,parent):
        sel=self.qlist.curselection()
        if not self.files: return messagebox.showinfo('Referência','Importe uma imagem antes.',parent=parent)
        p=self.files[sel[0] if sel else 0]
        with Image.open(p) as im:
            im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((790,540),Image.Resampling.LANCZOS)
        w=tk.Toplevel(parent); w.title('Recortar referência — '+p.name); w.configure(bg=PANEL); w.transient(parent); w.grab_set()
        self.label(w,'Arraste um retângulo que inclua o personagem inteiro e todos os acessórios.',10).pack(pady=8)
        W,H=im.size; photo=ImageTk.PhotoImage(im); c=tk.Canvas(w,width=W,height=H,highlightthickness=0); c.pack(); c.photo=photo; c.create_image(0,0,image=photo,anchor='nw')
        box=self.crops.get(p,(0,0,1,1)); rect=c.create_rectangle(box[0]*W,box[1]*H,box[2]*W-1,box[3]*H-1,outline='#f0cb87',width=2)
        state={'start':None,'box':box}
        def point(e): return max(0,min(W,e.x)),max(0,min(H,e.y))
        def press(e): state['start']=point(e)
        def drag(e):
            if state['start'] is None:return
            a,b=state['start']; x,y=point(e); x0,x1=sorted((a,x)); y0,y1=sorted((b,y)); c.coords(rect,x0,y0,x1,y1)
            if x1-x0>10 and y1-y0>10: state['box']=(x0/W,y0/H,x1/W,y1/H)
        c.bind('<ButtonPress-1>',press); c.bind('<B1-Motion>',drag); c.bind('<ButtonRelease-1>',drag)
        def close(): w.destroy(); parent.grab_set()
        def apply(): self.crops[p]=state['box']; close()
        def reset(): self.crops.pop(p,None); close()
        row=tk.Frame(w,bg=PANEL); row.pack(fill='x',pady=8); self.button(row,'Usar imagem inteira',reset).pack(side='left'); self.button(row,'Aplicar recorte',apply,True).pack(side='right'); w.protocol('WM_DELETE_WINDOW',close)

    def show_review(self):
        if not self.active: return
        p=self.active/'avaliacao.json'
        if not p.exists() and self.active.parent.name=='alternativas': p=self.active.parent.parent/'avaliacao.json'
        if not p.exists(): return messagebox.showinfo('Avaliação','Este projeto não possui avaliação de fidelidade.')
        report=json.loads(p.read_text(encoding='utf-8')); w=tk.Toplevel(self); w.title('Relatório de fidelidade'); w.geometry('680x450'); w.configure(bg=PANEL)
        txt=tk.Text(w,bg=BG,fg=TEXT,wrap='word',padx=14,pady=14); txt.pack(fill='both',expand=True)
        txt.insert('end',f"Alternativa recomendada: {report['selected']}\n\n")
        for section in ('plan','review'):
            for key,val in report.get(section,{}).items(): txt.insert('end',f'{key}: {val}\n\n')
        for v in report['candidates']: txt.insert('end',f"Tentativa {v['id']} — {v['resolution']}³ | T{v['threshold']} | {v['faces']:,} triângulos\n")
        txt.config(state='disabled'); self.button(w,'Abrir pasta com alternativas',lambda:open_path(p.parent)).pack(pady=6)

    def pick(self):
        ps = filedialog.askopenfilenames(filetypes=[('Imagens', '*.png *.jpg *.jpeg *.webp *.bmp')])
        bad = []
        for p in ps:
            try:
                with Image.open(p) as im: im.verify()
                if Path(p) not in self.files: self.files.append(Path(p))
            except Exception as e: bad.append(f'{Path(p).name}: {e}')
        if bad: messagebox.showerror('Imagem inválida', '\n'.join(bad))
        self.refresh_queue()
        if self.files:
            self.qlist.selection_set(len(self.files) - 1); self.on_pick_file(); self.status.set(f'{len(self.files)} referência(s) na fila')

    def clear_files(self):
        if self.busy: return
        self.files = []; self.crops.clear(); self.refresh_queue(); self.thumb.config(image='', text='PNG / JPG / WEBP\nCorpo inteiro, pose neutra\n(várias de uma vez = fila)')

    def refresh_queue(self):
        self.qlist.delete(0, 'end')
        for p in self.files: self.qlist.insert('end', p.name)

    def on_pick_file(self, e=None):
        sel = self.qlist.curselection()
        if sel:
            p = self.files[sel[0]]; self.name.set(p.stem); self.show_image(self.thumb, p, (236, 112), 'thumb')

    def show_image(self, widget, path, size, key):
        try:
            with Image.open(path) as im:
                pic = ImageOps.exif_transpose(im).convert('RGBA'); pic.thumbnail(size, Image.Resampling.LANCZOS); photo = ImageTk.PhotoImage(pic)
            self.images[key] = photo; widget.config(image=photo, text='')
        except Exception: widget.config(image='', text='Prévia indisponível')

    # ------------------------------------------------------------------ motor
    def save_settings(self):
        try:
            CONFIG.write_text(json.dumps({'engine': self.exe.get(), 'preset': self.preset.get(), 'provider': self.provider.get(), 'keep': self.keep.get(),
                'autocrop': self.autocrop.get(), 'clean': self.clean.get(), 'ground': self.ground.get(), 'target': self.target.get(), 'fmt': self.fmt.get(), 'fidelity':self.fidelity.get(), 'ollama':self.use_ollama.get(), 'ollama_model':self.ollama_model.get(), 'notes':self.notes}), encoding='utf-8')
        except OSError: pass

    def pick_engine(self):
        p = filedialog.askopenfilename(title='Selecione modelado-cli.exe', filetypes=[('Executável', 'modelado-cli.exe'), ('Executáveis', '*.exe')])
        if p: self.exe.set(p); self.save_settings(); self.status.set('Motor configurado')

    def test_engine(self):
        exe = self.exe.get() or engine.find_engine()
        if not exe or not Path(exe).is_file(): return messagebox.showinfo('Motor', 'Motor não encontrado. Use Baixar / Localizar.')
        self.append_log('\n$ modelado-cli --help\n'); self.status.set('Testando motor…')
        def work():
            self.events.put(('log', engine.engine_help(exe) + '\n')); self.events.put(('status', 'Teste do motor concluído — veja o log.'))
        threading.Thread(target=work, daemon=True).start()

    def append_log(self, s):
        self.log.config(state='normal'); self.log.insert('end', s);
        lines = int(self.log.index('end-1c').split('.')[0]);
        if lines > 600: self.log.delete('1.0', f'{lines-500}.0')
        self.log.see('end'); self.log.config(state='disabled')

    def set_proc(self, p):
        with self.lock: self.proc = p

    def generate(self):
        if self.busy or self.exporting or self.loading: return
        if not self.files: return messagebox.showinfo('Referência', 'Importe ao menos uma imagem.')
        exe = self.exe.get() or engine.find_engine()
        if not exe or not Path(exe).is_file():
            return messagebox.showinfo('Motor necessário', 'Instale o Modelado pelo botão Baixar e localize modelado-cli.exe. O aplicativo não inclui o motor de IA.')
        if shutil.disk_usage(ROOT).free < 512 * 1024 ** 2: return messagebox.showerror('Espaço insuficiente', 'Libere espaço para os projetos (ao menos 512 MB). Os pesos podem exigir mais espaço.')
        self.exe.set(exe); self.save_settings()
        opts = dict(res=PRESETS[self.preset.get()], provider=PROVIDERS[self.provider.get()], keep=self.keep.get(), autocrop=self.autocrop.get(), name=self.name.get().strip())
        opts.update(fidelity=self.fidelity.get(), ollama=self.use_ollama.get(), model=self.ollama_model.get().strip(), notes=self.notes, crops=dict(self.crops))
        jobs = list(self.files)
        self.last_completed = None; self.busy = True; self.viewer.set_paused(True); self.stop.clear(); self.go.config(state='disabled'); self.cancel.config(state='normal'); self.pbar.config(mode='indeterminate'); self.pbar.start(15)
        threading.Thread(target=self.worker, args=(exe, jobs, opts), daemon=True).start()

    def find_cached(self, key):
        for p in WORK.glob('*/projeto.json'):
            try:
                if json.loads(p.read_text(encoding='utf-8')).get('key') == key and (p.parent / 'mesh.glb').is_file():
                    engine.glb_stats(p.parent / 'mesh.glb'); return p.parent
            except Exception: pass
        return None

    def worker(self, exe, jobs, o):
        ok = 0; put = self.events.put
        models = engine.model_folder(exe, MODELS)
        put(('log', f'Pesos: {models or "pasta padrão do Modelado (reutilizada)"}\n'))
        for i, src in enumerate(jobs, 1):
            if self.stop.is_set(): break
            name = o['name'] if len(jobs) == 1 and o['name'] else src.stem
            put(('status', f'[{i}/{len(jobs)}] Gerando “{name}”… (primeira execução pode baixar pesos)')); put(('progress_reset', None)); put(('log', f'\n=== {name} ===\n'))
            folder = WORK / (time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6])
            try:
                folder.mkdir(); shutil.copy2(src, folder / ('referencia' + src.suffix.lower()))
                entrada = folder / 'entrada.png'
                if o['fidelity'] or src in o['crops']:
                    quality.prepare_reference(src, entrada, o['crops'].get(src)); info={'cropped':src in o['crops']}
                else: info = prep.prepare(src, entrada, autocrop=o['autocrop'])
                put(('log', ('Recorte manual aplicado; motor fará o enquadramento.\n' if info['cropped'] else 'Aspecto original preservado; motor fará o enquadramento.\n') if o['fidelity'] or src in o['crops'] else ('Imagem enquadrada automaticamente.\n' if info['cropped'] else 'Imagem apenas quadrada (fundo não uniforme ou sem recorte).\n')))
                key = engine.file_key(entrada, o['res'], o['keep'], exe, o['provider']); cached = None if o['fidelity'] or o['res'] >= 320 else self.find_cached(key)
                if cached:
                    shutil.rmtree(folder, ignore_errors=True); put(('log', 'Mesmo resultado já existe — reaproveitado, sem gastar GPU.\n')); put(('done', cached)); ok += 1; continue
                if o['fidelity']:
                    meta = quality.run(exe, entrada, folder, models, dict(o,name=name), lambda *a: put(a), self.stop, self.set_proc)
                else:
                    meta = engine.run_job(exe, entrada, folder, models, o['res'], o['provider'], o['keep'], lambda *a: put(a), self.stop, self.set_proc, high=o['res']>=320)
                meta.update(name=name, key=None if o['fidelity'] or o['res']>=320 else key, autocrop=info['cropped'])
                (folder / 'projeto.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8'); put(('done', folder)); ok += 1
            except InterruptedError: break
            except Exception as e: put(('error', f'{name}: {e}'))
        put(('finished', (ok, len(jobs))))

    def cancel_job(self):
        self.stop.set(); self.status.set('Cancelando… Se Ollama estiver respondendo, aguarde o término da chamada local.')
        with self.lock: proc = self.proc
        if proc and proc.poll() is None: threading.Thread(target=engine.kill_tree,args=(proc,),daemon=True).start()

    # ------------------------------------------------------------------ eventos
    def poll(self):
        try:
            for _ in range(60):
                typ, val = self.events.get_nowait()
                try: getattr(self, 'on_' + typ)(val)
                except Exception as e: self.status.set(f'Falha de interface: {e}')
        except queue.Empty: pass
        self.after(80, self.poll)

    def on_log(self, v): self.append_log(v)
    def on_status(self, v): self.status.set(v)
    def on_hw(self, info):
        if info:
            free = info['total'] - info['used']; rec = engine.suggest_preset(info)
            self.hw.set(f"{info['name']} · {free}/{info['total']} MB VRAM livres. Sugestão: {rec}. Auto protege VRAM; modo fidelidade usa CPU nas grades altas.")
            if not CONFIG.exists() and not self.busy: self.preset.set(rec)
        else: self.hw.set('Placa NVIDIA não detectada — modo Automático tenta GPU e cai para CPU.')
    def on_progress_reset(self, v): self.pbar.config(mode='indeterminate'); self.pbar.start(15)
    def on_progress(self, pct):
        self.pbar.stop(); self.pbar.config(mode='determinate', value=pct)
    def on_error(self, msg): self.status.set(msg); self.append_log('\n' + msg + '\n')
    def on_done(self, folder): self.status.set('Malha concluída e salva localmente'); self.last_completed = folder; self.refresh()
    def on_finished(self, r):
        self.busy = False; self.pbar.stop(); self.pbar.config(mode='determinate', value=0); self.go.config(state='normal'); self.cancel.config(state='disabled')
        ok, total = r
        if ok and getattr(self,'last_completed',None): self.load_project(self.last_completed)
        self.viewer.set_paused(False)
        if self.stop.is_set(): self.status.set('Cancelado')
        elif total > 1: self.status.set(f'Fila concluída: {ok} de {total} modelos gerados')

    # ------------------------------------------------------------------ projetos / viewer
    def refresh(self):
        self.hist.delete(0, 'end'); self.history = []
        for p in sorted(list(WORK.glob('*/projeto.json'))+list(WORK.glob('*/alternativas/*/projeto.json')), key=lambda p:(p.relative_to(WORK).parts[0],len(p.parts)==len(WORK.parts)+2,str(p)), reverse=True):
            try: meta = json.loads(p.read_text(encoding='utf-8')); self.history.append(p.parent); self.hist.insert('end', meta['name'])
            except Exception: pass

    def select_history(self, e):
        if not self.busy and not self.exporting and self.hist.curselection(): self.load_project(self.history[self.hist.curselection()[0]])

    def load_project(self, p):
        self.active = p; self.mesh = None
        self.meta = json.loads((p / 'projeto.json').read_text(encoding='utf-8'))
        m = self.meta; self.stats.set(f"{m['vertices']:,} vértices  ·  {m['faces']:,} triângulos  ·  {m['provider']}  ·  {m['seconds']} s")
        self.viewer.message('Carregando malha…')
        self.load_seq += 1; self.load_request = (self.load_seq,p); self._load_next()

    def _load_next(self):
        if self.loading or not self.load_request: return
        seq,p = self.load_request; self.load_request = None; self.loading = True
        def work():
            try:
                mesh = M.load_glb(p/'mesh.glb'); self.events.put(('loaded',(seq,p,mesh,M.build_cloud(mesh),None)))
            except Exception as e: self.events.put(('loaded',(seq,p,None,None,str(e))))
        threading.Thread(target=work,daemon=True).start()

    def on_loaded(self,r):
        seq,p,mesh,cloud,err = r; self.loading = False
        if seq == self.load_seq and p == self.active:
            if mesh is None: self.viewer.message('Não consegui abrir a malha: '+str(err))
            else:
                self.mesh = mesh; self.viewer.shade = self.shade.get(); self.viewer.set_cloud(cloud)
        self._load_next()

    def set_shade(self): self.viewer.shade = self.shade.get(); self.viewer.draw()

    def open_folder(self): open_path(self.active or WORK)

    def open3d(self):
        if not self.active: return messagebox.showinfo('Modelo', 'Gere ou selecione uma malha primeiro.')
        gui = Path(self.exe.get()).with_name('Modelado.exe') if self.exe.get() else None
        if gui and gui.is_file(): subprocess.Popen([str(gui), '--open', str(self.active / 'mesh.glb')], cwd=str(gui.parent))
        else:
            try: open_path(self.active / 'mesh.glb')
            except OSError: self.open_folder(); messagebox.showinfo('Visualizador', 'Abra mesh.glb no Blender ou Modelado.')

    # ------------------------------------------------------------------ exportar
    def export_original(self):
        if not self.active or self.busy or self.exporting: return
        dest = filedialog.asksaveasfilename(defaultextension='.glb',filetypes=[('GLB','*.glb')],initialfile='original.glb')
        if dest:
            try:
                shutil.copy2(self.active/'mesh.glb',dest); self.status.set('GLB original salvo, sem conversão de materiais.')
            except OSError as e: messagebox.showerror('Exportação',str(e))

    def export(self):
        if self.busy or self.exporting or self.loading: return
        if self.mesh is None: return messagebox.showinfo('Exportação', 'Selecione um modelo carregado primeiro.')
        fmt = self.fmt.get(); ext = fmt.lower(); base = re.sub(r'[^\w\-]+', '_', self.meta.get('name', 'modelo')) or 'modelo'
        dest = filedialog.asksaveasfilename(defaultextension='.' + ext, filetypes=[(fmt, '*.' + ext)], initialfile=f'{base}.{ext}')
        if not dest: return
        clean, ground, tri = self.clean.get(), self.ground.get(), TARGETS[self.target.get()]; mesh = self.mesh; self.save_settings()
        if Path(dest).resolve() == (self.active/'mesh.glb').resolve(): return messagebox.showerror('Exportação','Escolha outro arquivo para preservar o original.')
        self.exporting = True; self.export_btn.config(state='disabled'); self.viewer.set_paused(True)
        self.status.set('Otimizando e exportando…')
        def work():
            try:
                m = mesh
                if clean: m = M.remove_floaters(m)
                if ground: m = M.place_on_ground(m)
                if tri: m = M.decimate(m, tri)
                tmp = Path(dest).with_name('.'+Path(dest).name+'.'+uuid.uuid4().hex[:8]+'.tmp')
                try:
                    M.SAVERS[fmt](tmp, m); os.replace(tmp,dest)
                finally:
                    tmp.unlink(missing_ok=True)
                self.events.put(('exported', (dest, m, M.build_cloud(m), Path(dest).stat().st_size / 1e6)))
            except Exception as e: self.events.put(('error', f'Falha ao exportar: {e}'))
            finally: self.events.put(('export_finished',None))
        threading.Thread(target=work, daemon=True).start()

    def on_export_finished(self, _):
        self.exporting = False; self.export_btn.config(state='normal'); self.viewer.set_paused(False)

    def on_exported(self, r):
        dest, m, cloud, mb = r
        self.viewer.set_cloud(cloud, keep_view=True)
        self.stats.set(f'Resultado exportado: {m.nv:,} vértices  ·  {m.nf:,} triângulos  ·  {mb:.1f} MB')
        self.status.set('Exportado: ' + dest); self.append_log(f'\nExportado {dest}\n')

    def close(self):
        self.save_settings()
        if self.exporting: return messagebox.showinfo('Exportação','A exportação está em andamento.')
        if self.busy:
            if not messagebox.askyesno('Sair', 'Cancelar o processamento e fechar?'): return
            self.cancel_job(); self.after(300, self.close_when_done)
        else: self.destroy()

    def close_when_done(self):
        if self.busy: self.after(300, self.close_when_done)
        else: self.destroy()


if __name__ == '__main__': Studio().mainloop()
