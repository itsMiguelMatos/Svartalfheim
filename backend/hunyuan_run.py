"""Runs in the isolated upstream Hunyuan3D environment; no Blender needed."""
import argparse, json, sys, gc
from pathlib import Path

def staged_pipeline(weights, sub):
    """Only one neural component resident at a time; use the upstream sampler."""
    import torch, yaml, psutil
    from safetensors import safe_open
    from hy3dgen.shapegen.pipelines import (
        Hunyuan3DDiTFlowMatchingPipeline, instantiate_from_config,
    )
    folder = Path(weights) / sub
    with (folder / 'config.yaml').open(encoding='utf-8') as f:
        config = yaml.safe_load(f)
    ckpt = folder / 'model.fp16.safetensors'
    if not ckpt.is_file():
        raise FileNotFoundError(ckpt)
    def log(message):
        print(f'[RAM adaptativa] {message}; livre: {psutil.virtual_memory().available/1024**3:.2f} GiB', flush=True)
    class LazyPart:
        def __init__(self, name):
            self.name, self.obj = name, None
        def load(self):
            if self.obj is None:
                log('Carregando ' + self.name)
                # Keep the original upstream constructor and checkpoint strictness.
                obj = instantiate_from_config(config[self.name])
                prefix = self.name + '.'
                with safe_open(str(ckpt), framework='pt', device='cpu') as f:
                    state = {k[len(prefix):]: f.get_tensor(k) for k in f.keys() if k.startswith(prefix)}
                    if state or self.name != 'conditioner':
                        obj.load_state_dict(state, strict=self.name != 'vae')
                    del state
                self.obj = obj.to(device='cpu', dtype=torch.float32).eval()
                gc.collect()
                log(self.name + ' pronto')
            return self.obj
        def release(self):
            if self.obj is not None:
                self.obj = None
                gc.collect()
                log(self.name + ' liberado')
        def to(self, *args, **kwargs):
            # Pipeline constructor calls .to(); actual conversion is in load().
            return self
        def __getattr__(self, key):
            if key.startswith('_'):
                raise AttributeError(key)
            return getattr(self.load(), key)
        def __call__(self, *args, **kwargs):
            return self.load()(*args, **kwargs)
    class StagedPipeline(Hunyuan3DDiTFlowMatchingPipeline):
        def set_surface_extractor(self, mc_algo):
            self.forja_mc_algo = mc_algo
        def encode_cond(self, *args, **kwargs):
            # Guidance metadata is read upstream before image encoding.
            self.model.release()
            try:
                return super().encode_cond(*args, **kwargs)
            finally:
                self.conditioner.release()
        def prepare_latents(self, *args, **kwargs):
            try:
                return super().prepare_latents(*args, **kwargs)
            finally:
                self.vae.release()
        def _export(self, latents, output_type='trimesh', box_v=1.01,
                    mc_level=0.0, num_chunks=2048, octree_resolution=256,
                    mc_algo=None, enable_pbar=True):
            self.model.release()
            self.conditioner.release()
            vae = self.vae.load()
            # Set the upstream marching-cubes implementation on the real VAE.
            algo = getattr(self, 'forja_mc_algo', mc_algo)
            if algo is not None:
                from hy3dgen.shapegen.models.autoencoders import SurfaceExtractors
                vae.surface_extractor = SurfaceExtractors[algo]()
            free = psutil.virtual_memory().available / 1024**3
            chunks = min(num_chunks, 256 if free < 3 else 512 if free < 5 else 2048)
            log(f'Extraindo malha em blocos de {chunks}, grade {octree_resolution}')
            try:
                return super()._export(latents, output_type=output_type, box_v=box_v,
                    mc_level=mc_level, num_chunks=chunks, octree_resolution=octree_resolution,
                    mc_algo=mc_algo, enable_pbar=enable_pbar)
            finally:
                self.vae.release()
    return StagedPipeline(vae=LazyPart('vae'), model=LazyPart('model'),
        conditioner=LazyPart('conditioner'), scheduler=instantiate_from_config(config['scheduler']),
        image_processor=instantiate_from_config(config['image_processor']), device='cpu', dtype=torch.float32)

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True);p.add_argument('--refs',required=True);p.add_argument('--model',choices=['mini','mv'],required=True);p.add_argument('--profile',choices=['economico','equilibrado','maximo'],required=True);p.add_argument('--output',required=True);p.add_argument('--weights',required=True);a=p.parse_args()
    sys.path.insert(0,a.repo)
    import torch
    from PIL import Image
    from hy3dgen.rembg import BackgroundRemover
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    torch.set_num_threads(3);torch.set_num_interop_threads(1)
    refs=json.loads(Path(a.refs).read_text(encoding='utf-8'));images={}; remover=None
    for angle,path in refs.items():
        im=Image.open(path).convert('RGBA')
        if im.getchannel('A').getextrema()[0]==255:
            if remover is None:remover=BackgroundRemover()
            im=remover(im.convert('RGB')).convert('RGBA')
        if not im.getchannel('A').getbbox():raise ValueError('Segmentação vazia: '+angle)
        images[angle]=im
        print('Referência preparada:',angle,flush=True)
    del remover;gc.collect()
    sub='hunyuan3d-dit-v2-mini' if a.model=='mini' else 'hunyuan3d-dit-v2-mv'
    steps,grid={'economico':(25,256),'equilibrado':(50,320),'maximo':(70,384)}[a.profile]
    print('Carregando Hunyuan3D em CPU float32. Geometria sem textura.',flush=True)
    pipe=staged_pipeline(a.weights,sub) if a.model=='mini' else Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(a.weights,subfolder=sub,variant='fp16',use_safetensors=True,device='cpu',dtype=torch.float32)
    print(f'Inferência: {steps} passos, grade {grid}, blocos de 2048.',flush=True)
    mesh=pipe(image=images['front'] if a.model=='mini' else images,num_inference_steps=steps,octree_resolution=grid,num_chunks=2048,mc_algo='mc',generator=torch.Generator(device='cpu').manual_seed(12345),output_type='trimesh')[0]
    if mesh is None or not len(mesh.faces):raise RuntimeError('Hunyuan não produziu geometria')
    mesh.export(a.output);print('GLB gravado:',a.output,flush=True)
if __name__=='__main__':main()
