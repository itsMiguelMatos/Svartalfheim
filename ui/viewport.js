import * as T from './vendor/three.module.js';
import {OrbitControls} from './vendor/OrbitControls.js';
import {GLTFLoader} from './vendor/GLTFLoader.js';
export function viewport(canvas,onPick,onError){
 const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true});
 const scene=new T.Scene(), camera=new T.OrthographicCamera(-2,2,2,-2,.001,1000);
 const controls=new OrbitControls(camera,canvas);
 scene.add(new T.HemisphereLight(0xffffff,0x9096a2,2.1));
 const lamp=new T.DirectionalLight(0xffffff,2);lamp.position.set(3,5,4);scene.add(lamp);
 const loader=new GLTFLoader(), ray=new T.Raycaster(), center=new T.Vector3();
 let model,lod,generation=0,frame=0,last=0,drag=false,wire=false,extent=2,lost=false,dpr=1,start;
 function resize(){const w=canvas.clientWidth,h=canvas.clientHeight;if(!h||!w)return;
  renderer.setPixelRatio(drag?dpr:Math.min(devicePixelRatio,1.5));renderer.setSize(w,h,false);
  camera.left=-extent*w/h;camera.right=extent*w/h;camera.top=extent;camera.bottom=-extent;camera.updateProjectionMatrix();draw();}
 function draw(){if(frame||lost)return;frame=requestAnimationFrame(t=>{frame=0;if(drag&&t-last<32){draw();return;}
  last=t;const begin=performance.now();renderer.render(scene,camera);
  if(drag&&performance.now()-begin>28&&dpr>.75){dpr=.75;resize();}});}
 function dragging(v){drag=v;lamp.visible=!v;if(lod&&model){lod.visible=v;model.visible=!v;}resize();}
 controls.addEventListener('change',draw);controls.addEventListener('start',()=>dragging(true));controls.addEventListener('end',()=>dragging(false));
 new ResizeObserver(resize).observe(canvas.parentElement);
 function dispose(root){if(!root)return;scene.remove(root);const textures=new Set(),mats=new Set(),geos=new Set();
 root.traverse(n=>{if(!n.isMesh)return;geos.add(n.geometry);for(const m of [].concat(n.material)){mats.add(m);for(const value of Object.values(m))if(value?.isTexture)textures.add(value);}});
 for(const t of textures){t.source?.data?.close?.();t.dispose();}for(const m of mats)m.dispose();for(const g of geos)g.dispose();}
 function angle(deg){const a=deg*Math.PI/180;controls.target.copy(center);camera.position.copy(center).add(new T.Vector3(Math.sin(a),0,Math.cos(a)).multiplyScalar(extent*4));camera.zoom=1;camera.updateProjectionMatrix();controls.update();draw();}
 function setWire(){for(const root of [model,lod])root?.traverse(o=>{if(o.isMesh)for(const m of [].concat(o.material))m.wireframe=wire;});draw();}
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;onError('Contexto WebGL interrompido. A revisão está salva.');});
 canvas.addEventListener('webglcontextrestored',()=>{lost=false;resize();draw();onError('Contexto WebGL restaurado.');});
 canvas.addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY]});
 canvas.addEventListener('pointerup',e=>{if(!model||!start||Math.hypot(e.clientX-start[0],e.clientY-start[1])>4)return;
 const b=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-b.left)/b.width*2-1,1-(e.clientY-b.top)/b.height*2),camera);
 const hit=ray.intersectObject(model,true)[0];if(!hit)return;let n=hit.object;while(n&&!n.userData.forja_id)n=n.parent;if(n)onPick(n.userData.forja_id,hit.point);});
 return {angle,wire(){wire=!wire;setWire();},async load(url,lodUrl){const epoch=++generation;
 if(!url){dispose(model);dispose(lod);model=lod=null;draw();return;}
 const loaded=(await loader.loadAsync(url)).scene;
 if(generation!==epoch){dispose(loaded);return;}
 dispose(model);dispose(lod);lod=null;model=loaded;scene.add(model);
 const box=new T.Box3().setFromObject(model);box.getCenter(center);const sz=box.getSize(new T.Vector3());extent=Math.max(sz.y,Math.hypot(sz.x,sz.z),.001)*.56;
 camera.near=Math.max(.00001,extent*.0001);camera.far=extent*18;resize();angle(0);setWire();
 if(lodUrl){const light=(await loader.loadAsync(lodUrl)).scene;if(generation!==epoch){dispose(light);return;}lod=light;scene.add(lod);dragging(drag);setWire();}
 }};
}
