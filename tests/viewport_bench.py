"""Headless Chromium bridge harness forwards the production API to a real gRPC service."""
import os,asyncio,sys,json,time,threading,tempfile,shutil,math,statistics
from pathlib import Path
import numpy as np
from playwright.async_api import async_playwright
from http.server import ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"studio")]
from desktop import Bridge,Files
from server import start
from service import uid
import mesh
import psutil

async def main():
    base=Path(tempfile.mkdtemp());srv,s,port,t=start(base);b=Bridge(port,t,base)
    p=b.call("CreateProject","",{"name":"Svartalfheim · teste de bancada"})["id"]
    assets=base/p/"assets";k=uid();shutil.copyfile(ROOT/"assets"/"referencia-svartalfheim.webp",assets/(k+".input"))
    b.call("UpdateProject",p,{"op":"sheet","asset":k})
    def load(path):
        k=uid();shutil.copyfile(path,assets/(k+".input"))
        job=b.call("StartJob",p,{"kind":"import","asset":k},b.call("GetProject",p)["head"])
        for _ in range(800):
            j=b.call("GetJob",p,{},"",job["id"])
            if j["status"]=="done":return
            if j["status"] in ("failed","paused"):raise RuntimeError(j)
            time.sleep(.1)
        raise TimeoutError()
    await asyncio.to_thread(load,ROOT/"evidencias"/"03-editada.glb")
    http=ThreadingHTTPServer(("127.0.0.1",0),Files);http.root=base;http.key=uid();threading.Thread(target=http.serve_forever,daemon=True).start()
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=os.getenv("FORJA_TEST_CHROMIUM") or shutil.which("chromium"),headless=True,args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
        page=await browser.new_page(viewport={"width":1440,"height":900})
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        for key in ("call","watch"):
            async def handler(*args,fn=getattr(b,key)):return await asyncio.to_thread(fn,*args)
            await page.expose_function("bridge_"+key,handler)
        await page.add_init_script("""window.pywebview={api:{call:(...a)=>bridge_call(...a),watch:(...a)=>bridge_watch(...a)}};
        window.stats={times:[],latency:[],capture:false,lastPointer:null};
        addEventListener('pointermove',()=>{if(stats.capture)stats.lastPointer=performance.now()},true);
        const draw=WebGL2RenderingContext.prototype.drawElements;
        WebGL2RenderingContext.prototype.drawElements=function(...args){
         const n=performance.now(),last=stats.times.at(-1);
         if(stats.capture && (!last || n-last>8)){stats.times.push(n);if(stats.lastPointer!==null){stats.latency.push(n-stats.lastPointer);stats.lastPointer=null;}}
         return draw.apply(this,args);
        };""")
        await page.goto(f"http://127.0.0.1:{http.server_port}/app/{http.key}/index.html")
        await page.wait_for_function("document.querySelector('#measure').textContent.includes('triângulos')",timeout=20000)
        await page.wait_for_timeout(800)
        await page.locator("#compare").click()
        await page.screenshot(path=str(ROOT/"evidencias"/"bancada.png"))
        # Corrugated grid with 209 × 209 quads, totaling 87,362 triangles.
        rows,cols=210,210
        y,x=np.mgrid[0:rows,0:cols];xx=x/(cols-1)*2-1;yy=y/(rows-1)*2-1
        v=np.stack((xx,yy,.18*np.sin(xx*7)*np.cos(yy*9)),axis=-1).reshape(-1,3)
        ids=np.arange(rows*cols).reshape(rows,cols);q=np.stack([ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1]],axis=-1)
        f=q[:,:,[0,1,2,0,2,3]].reshape(-1,3)
        m=base/"bench.glb";mesh.save_glb(m,mesh.Mesh(v,f));await asyncio.to_thread(load,m)
        await page.wait_for_function("document.querySelector('#measure').textContent.includes('87.362')",timeout=20000)
        await page.wait_for_timeout(1200)
        box=await page.locator("#viewport").bounding_box()
        x=box["x"]+box["width"]*.55;y=box["y"]+box["height"]*.48
        await page.mouse.move(x,y);await page.mouse.down();await page.evaluate("stats.capture=true")
        for n in range(110):
            await page.mouse.move(x+n,y+math.sin(n/14)*32);await asyncio.sleep(.015)
        await page.mouse.up();data=await page.evaluate("stats.capture=false;stats")
        times=data["times"];assert len(times)>4,(errors,times)
        await page.evaluate("""window.gl=document.querySelector('#viewport').getContext('webgl2');
        window.ext=gl.getExtension('WEBGL_lose_context');ext.loseContext();""")
        await page.wait_for_function("document.querySelector('#notice').textContent.includes('interrompido')")
        await page.evaluate("ext.restoreContext()")
        await page.wait_for_function("document.querySelector('#notice').textContent.includes('restaurado')")
        await page.evaluate("stats.times=[];stats.capture=true;document.querySelector('#frame').click()")
        await page.wait_for_function("stats.times.length>0")
        assert not errors,errors
        out=dict(environment="Chromium headless / SwiftShader (software Linux)",chromium=browser.version,triangles=len(f),
                 lod_triangles=__import__("engine").glb_stats(base/p/"revs"/b.call("GetProject",p)["head"]/"lod.glb")[1],
                 draw_calls_sampled=len(times),fps=(len(times)-1)*1000/(times[-1]-times[0]),median_pointer_to_draw_submit_ms=statistics.median(data["latency"]),
                 context_restored_and_redrawn=True,backend_rss_mib=psutil.Process().memory_info().rss/2**20,page_errors=errors)
        (ROOT/"evidencias"/"viewport.json").write_text(json.dumps(out,indent=2));print(out)
        await browser.close()
    http.shutdown();s.close();srv.stop(0);b._channel.close();shutil.rmtree(base)
if __name__=="__main__":asyncio.run(main())
