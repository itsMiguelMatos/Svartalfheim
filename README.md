# Svartalfheim · FORJA 3D

Local 3D modeling and reconstruction workbench for Windows x64. FORJA brings reference preparation, mesh reconstruction, part-level editing and revision comparison into a single desktop environment. The 0.5 release uses Python, gRPC, Blender and a Three.js viewport inside WebView2.

![FORJA 3D workbench](evidencias/bancada.png)

## Getting started

The Windows distribution is built in two formats: an NSIS installer and a portable ZIP containing the launcher and Python runtime. See the [release page](https://github.com/DevNidhogg/Svartalfheim/releases) for published binaries. The release assets must be uploaded separately; a source checkout is not the installed application.

1. Install or extract the complete Windows distribution, then launch FORJA 3D.exe.
2. Open **Verificar motores** and select the available Blender and Modelado installations.
3. Create a project, import reference images and approve the masks and calibration of each independent view.
4. Select the calibrated CPU silhouette backend or a supported Modelado backend.
5. Inspect the mesh, select a region or part, edit geometry or material, and export a revision.

Detailed instructions in Portuguese: [0.5 user guide](LEIA-ME-0.5.md).

## Reconstruction and editing

The CPU backend intersects calibrated orthographic silhouettes to construct a volumetric approximation. Independent masks constrain the occupied region from each direction. Blender converts the reconstructed geometry into editable assets and renders orthographic comparisons. Concavities and thin features are not reliably reconstructed by silhouettes alone.

The Modelado adapter invokes an externally installed CLI. DirectML, CPU and INT8 options depend on the capabilities reported by that executable. The external engines and their model weights are not included in this source repository. A separate ComfyUI/Zero123 integration can propose novel views; those inferred views are excluded from independent-view quality metrics.

Mesh editing operates on stable part identifiers. The application can separate selected faces, place a parametric accessory, apply local scale and translation, assign uniform PBR materials and lock parts. A revision retains its geometry and history. Original GLB export preserves its hierarchy and materials; conversion through legacy paths may flatten the hierarchy.

![Reference and revision comparison](evidencias/comparacao.png)

## Architecture

```mermaid
flowchart LR
    UI["WebView2 / Three.js"] --> B["desktop.py · bridge"]
    B -->|"authenticated gRPC · loopback"| S["studio/server.py"]
    S --> P["service.py · project state / SQLite"]
    S --> W["worker.py · job lifecycle"]
    W --> H["hull.py · CPU silhouettes"]
    W --> M["Modelado CLI"]
    W --> BL["Blender subprocess"]
    W --> O["Ollama · local critic"]
    W --> Q["quality.py · view metrics"]
    Q --> P
    P --> R["GLB, renders, revisions"]
    R --> UI
```

The desktop process starts a local gRPC service and uses a per-session authentication token. The protobuf contract in [studio/forja.proto](studio/forja.proto) defines project management, generation jobs, revision edits and chat instructions. Generation exposes an event stream for progress. External engines run in subprocesses; the workspace stores original images, masks, geometry, renders and revision state.

| Component | Responsibility |
|---|---|
| `desktop.py`, `bootstrap.py` | Windows desktop entry point, WebView and RPC bridge |
| `studio/server.py`, `studio/service.py` | Local RPC endpoints, persistent project state, job and revision records |
| `studio/worker.py`, `studio/hull.py` | Job execution and calibrated silhouette reconstruction |
| `studio/modeling.py`, `mesh.py` | Blender integration, geometry manipulation and export |
| `studio/novel.py`, `studio/external.py` | Optional external view synthesis and engine discovery |
| `quality.py` | Silhouette overlap, contour, extent and visible color comparison |
| `ui/` | Local frontend, GLTF loading, selection and orbit controls |
| `build/` | Pinned Windows runtime dependencies, hash manifest and NSIS packaging |

## Resource management

Heavy jobs are serialized. The worker reserves 4 GiB of available RAM and can interrupt subprocesses if memory pressure exceeds the configured boundary. Blender runs on CPU with two threads; the Ollama integration requests CPU inference and model unloading after the request. The pause operation reaches a checkpoint before stopping, and resume restarts the incomplete stage.

The viewport uses a reduced geometry representation during interaction. In the recorded Chromium/SwiftShader software-rendering experiment, the source mesh had 87,362 triangles and the interaction LOD had 24,000 triangles. The recorded rotation rate was 29.95 FPS. This is a software-rendering measurement, not a benchmark of a GTX 1050 or Windows WebView2.

## Semantic refinement

The Ollama service is contacted locally. Vision-capable models may describe references, critique renders and propose bounded operations. Text-only models can discuss metrics and selected parts. The application validates allowed operations rather than executing model-generated code. Proposed changes can be reviewed; metric regressions or critical semantic failures can reject a candidate. These scores do not certify anatomical accuracy or artistic quality.

## Building from source

Windows x64, Python 3.12, NSIS 3 and WebView2 Runtime are required for the Windows build. Blender and the optional inference engines are separately installed.

```powershell
py -3.12 -m pip install -r build/requirements-win.txt
py -3.12 desktop.py
```

To package the installer and portable distribution:

```powershell
py -3.12 build/package.py
```

The packaging script obtains a pinned embedded Python runtime and wheels and checks recorded hashes. The outputs are written to `dist/`. Source builds use the system font fallback; the original Windows distribution is unchanged.

## Evidence and limitations

[Acceptance report](evidencias/RELATORIO.md) · [Viewport benchmark](evidencias/viewport.json) · [Distribution hashes](evidencias/distribuicao.json)

The supplied 0.5 evidence exercises CPU reconstruction, Blender rendering, part editing, locked-part preservation, undo/redo, authenticated gRPC and WebGL context recovery. The Windows distribution was assembled on Linux; native Windows installation, real DirectML inference, real Ollama responses and Zero123 generation were not validated in that environment. The binaries are unsigned. The result is not a general-purpose text-to-3D foundation model, automatic rigging system or production-ready retopology solution.

Bundled third-party components retain their original notices. Three.js license: [ui/vendor/THREE-LICENSE](ui/vendor/THREE-LICENSE). No new license for the original application has been inferred.
