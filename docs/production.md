# Produção assistida / 0.8 EXP

Os recursos da antiga oficina 0.7 e da produção 0.8 já estão incorporados a `backend/` e `desktop/`. Não aplique os instaladores incrementais antigos sobre este checkout.

## Oficina e revisão

Configure blender.exe em Motores (Blender 4.2+). Selecione uma revisão GLB e use Abrir oficina no Blender. O painel FORJA permite reparar e separar malhas, lapidar vértices elegíveis, criar rig genérico, vincular peças a ossos, gerar UV, escala, conectores simples e STL por peça. Faça a revisão de topologia, encaixes, espessuras e tolerâncias no Blender e no fatiador.

## Reconstrução regional

No painel 08, Shift+clique e ajuste o raio da seleção. Importe uma imagem isolada da peça, gere uma candidata com Hunyuan Mini, visualize-a e, se estiver adequada, crie uma nova revisão com corte e peça alinhada. O corte é esférico, a peça permanece independente e não há soldagem automática. Malhas abertas ou bloqueios podem impedir a alteração. A lapidação conserva quinas e pode retornar nenhum vértice interno elegível; não gera detalhes novos.

Para adaptar uma imagem com texto e inspiração, execute `INSTALAR_REFERENCIA.cmd`. O ambiente opcional usa SD 1.5 img2img e IP-Adapter, em CPU FP32, resolução 512, strength 0,42 e 40 passos. Os pesos são baixados na primeira execução autorizada. Consulte as licenças do [SD 1.5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5) e [IP-Adapter](https://huggingface.co/h94/IP-Adapter). Sem adaptação, deixe instrução e inspiração vazias e forneça a peça pronta.

## Cor e rig

A projeção usa as referências visíveis, não gera PBR nem recupera regiões ocultas. O modo argila é visual. Para rig visual, configure Ollama com modelo que anuncie capacidade vision. O serviço estima landmarks em render frontal e gera uma armature de 17 ossos, pesos por distância e pose de teste. Não é UniRig nem rig final; mãos, armas e capa precisam de inspeção manual. As modificações geram novas revisões.
