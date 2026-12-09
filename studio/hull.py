"""Intersection of independently aligned orthographic silhouettes; Y up in glTF."""
import math
import numpy as np
from PIL import Image
import mesh

def reconstruct(views,target,resolution=104):
    n=resolution
    grid=(np.arange(n)+.5)/n-.5
    x,y,z=np.meshgrid(grid,grid,grid,indexing="ij",sparse=True)
    solid=np.ones((n,n,n),bool)
    photos={}
    for angle,path in views.items():
        img=np.asarray(Image.open(path).convert("RGBA").resize((320,320)))
        theta=math.radians(int(angle))
        u=np.clip(((x*math.cos(theta)-z*math.sin(theta)+.5)*320).astype(int),0,319)
        v=np.clip(((.5-y)*320).astype(int),0,319)
        solid &= img[v,u,3]>127
        photos[int(angle)]=img
    if solid.sum()<32: raise ValueError("Interseção insuficiente. Confira o alinhamento das quatro vistas.")
    padded=np.pad(solid,1)
    vertices=[]; faces=[]; colors=[]
    patterns=[(0,-1,[(0,0,0),(0,0,1),(0,1,1),(0,1,0)]),(0,1,[(1,0,0),(1,1,0),(1,1,1),(1,0,1)]),
              (1,-1,[(0,0,0),(1,0,0),(1,0,1),(0,0,1)]),(1,1,[(0,1,0),(0,1,1),(1,1,1),(1,1,0)]),
              (2,-1,[(0,0,0),(0,1,0),(1,1,0),(1,0,0)]),(2,1,[(0,0,1),(1,0,1),(1,1,1),(0,1,1)])]
    for axis,sign,offsets in patterns:
        region=[slice(1,n+1)]*3
        region[axis]=slice(1+sign,n+1+sign)
        cells=np.argwhere(solid & ~padded[tuple(region)])
        if not len(cells): continue
        points=(cells[:,None,:]+np.asarray(offsets)[None,:,:]).reshape(-1,3)
        vertices.append(points)
    corners=np.concatenate(vertices)
    verts,idx=np.unique(corners,axis=0,return_inverse=True)
    quads=idx.reshape(-1,4)
    triangles=quads[:,[0,1,2,0,2,3]].reshape(-1,3)
    verts=verts.astype(np.float32)/n-.5
    # Visibility via per-view depth buffering; use observed RGB only where a vertex is on the surface.
    edges=np.sort(np.concatenate([quads[:,[0,1]],quads[:,[1,2]],quads[:,[2,3]],quads[:,[3,0]]]),axis=1)
    edges=np.unique(edges,axis=0)
    source=np.concatenate([edges[:,0],edges[:,1]]); dest=np.concatenate([edges[:,1],edges[:,0]])
    degree=np.bincount(source,minlength=len(verts))[:,None]
    for step in (.45,-.48,.45,-.48,.45):
        summed=np.zeros_like(verts); np.add.at(summed,source,verts[dest])
        verts+=step*(summed/np.maximum(degree,1)-verts)
    normals=mesh.vertex_normals(verts,triangles)
    acc=np.zeros_like(verts); total=np.zeros(len(verts))
    for angle,img in photos.items():
        a=math.radians(angle); direction=np.array([math.sin(a),0,math.cos(a)])
        u=np.clip(((verts[:,0]*math.cos(a)-verts[:,2]*math.sin(a)+.5)*320).astype(int),0,319)
        v=np.clip(((.5-verts[:,1])*320).astype(int),0,319)
        depth=verts@direction; vis=np.full(320*320,-np.inf); pixel=v*320+u
        np.maximum.at(vis,pixel,depth)
        w=np.maximum(normals@direction,0)*(depth>=vis[pixel]-1.5/n)*(img[v,u,3]>127)
        acc+=img[v,u,:3]/255*w[:,None];total+=w
    colors=np.full_like(verts,.38); ok=total>0;colors[ok]=acc[ok]/total[ok,None]
    mesh.save_glb(target,mesh.Mesh(verts,triangles,colors))
    return {"occupied":int(solid.sum()),"grid":n,"faces":len(triangles)}
