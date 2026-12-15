"""CPU image-to-image adapter. Separate venv, never imports torch into FORJA."""
import argparse, os
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--base',required=True);p.add_argument('--inspiration');p.add_argument('--prompt',required=True);p.add_argument('--output',required=True);p.add_argument('--strength',type=float,default=.42);p.add_argument('--offline',action='store_true');a=p.parse_args()
    if not .15<=a.strength<=.65: raise ValueError('Strength fora do limite')
    if a.offline:os.environ['HF_HUB_OFFLINE']='1'
    import torch
    from PIL import Image,ImageOps
    from diffusers import StableDiffusionImg2ImgPipeline
    torch.set_num_threads(3)
    def load(path):
        im=Image.open(path).convert('RGB');return ImageOps.pad(im,(512,512),color=(120,120,120))
    print('Carregando SD 1.5 CPU FP32',flush=True)
    pipe=StableDiffusionImg2ImgPipeline.from_pretrained('stable-diffusion-v1-5/stable-diffusion-v1-5',torch_dtype=torch.float32,local_files_only=a.offline).to('cpu')
    pipe.enable_attention_slicing('max');pipe.enable_vae_slicing()
    kw={}
    if a.inspiration:
        pipe.load_ip_adapter('h94/IP-Adapter',subfolder='models',weight_name='ip-adapter_sd15.bin',local_files_only=a.offline);pipe.set_ip_adapter_scale(.35);kw['ip_adapter_image']=load(a.inspiration)
    print('Adaptando referência; nenhuma geometria foi alterada',flush=True)
    result=pipe(prompt='isolated single 3D model component, consistent original design, '+a.prompt,negative_prompt='multiple objects, text, logo, background clutter, extra limbs',image=load(a.base),strength=a.strength,num_inference_steps=40,guidance_scale=6.5,generator=torch.Generator(device='cpu').manual_seed(42),**kw).images[0]
    result.save(a.output);print('Referência gerada:',a.output,flush=True)
if __name__=='__main__':main()
