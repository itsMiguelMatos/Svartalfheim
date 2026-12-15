# FORJA 0.8 EXP — produção assistida local

Atualização incremental para a versão 0.6 com patches de memória e oficina 0.7. Não substitui `desktop.py`, `backend/hunyuan_run.py`, `backend/engines.py`, os pesos, o banco SQLite, os projetos ou as revisões. Não use o EXE antigo. Feche o FORJA antes de instalar.

## Instalação

Extraia este ZIP em `D:\Forja\atualizacao08` (mantenha os arquivos juntos). No PowerShell:

```powershell
cd D:\Forja
.\runtime\Scripts\python.exe .\atualizacao08\INSTALAR_FORJA08.py
.\runtime\Scripts\python.exe desktop.py
```

O instalador cria backup dos arquivos alterados em `patch_backups\production08_*`. Se o código local não corresponder aos marcadores conhecidos, ele falha sem alterar arquivos. A edição do campo Blender em Motores passa a aceitar colagem e é salva pelo RPC existente. Caminho informado pelo usuário: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` (verifique a existência). Nenhum motor é baixado nessa instalação.

## Primeiros testes sem regenerar Atos

Selecione a revisão R1 do Atos. Role o painel direito até **08 / Produção assistida**. Clique em **Projetar cores das vistas importadas**. Cria uma revisão GLB independente, com materiais por vista e UV projetada. A projeção é aproximada, não é geração PBR nem recuperação de cor oculta; imagens com enquadramento diferente podem ficar deslocadas. Imagens frontais não devem ser copiadas indiscriminadamente para costas. Alterne **Modo argila** para comparar. A R1 permanece intacta. Para exportar a malha neutra original, selecione R1 (o modo argila é apenas visual).

**Lapidar região**: Shift+clique, ajuste raio, clique no botão. Suavização conservadora que exclui bordas e quinas acima de 35°. Não inventa detalhes. **Separar componentes desconectados**: cria objetos reais somente se houver ilhas desconectadas; não é segmentação semântica. A árvore permite ocultar malhas existentes, sem alterar a geometria.

## Reconstrução regional

1. Selecione R1 (ou uma revisão sem armature). Shift+clique na cabeça ou mão; ajuste raio para a região desejada. A seleção é uma esfera 3D, não uma máscara semântica. O centro vem da superfície clicada.
2. Em Recorte original, importe uma imagem isolada da peça, sem o resto do corpo. Sem adaptação por IA, deixe a instrução e inspiração vazias. Use o perfil Equilibrado ou Máximo se houver memória/tempo; o Hunyuan existente executa os parâmetros reais.
3. Clique **Gerar peça candidata**. O Hunyuan Mini reconstrói a peça separadamente; não muda a revisão de origem. As candidatas ficam no projeto, com imagem usada e GLB persistentes.
4. Visualize a peça isolada. Volte à malha original. Se decidir aplicar, clique **Criar revisão com corte e peça alinhada**. Esta operação faz corte booleano esférico com Blender, valida fechamento das malhas cortadas e insere o candidato centralizado e dimensionado. A peça nova continua independente; não faz soldagem, registro semântico, ajuste automático de encaixes ou preenchimento de lacunas. Não deve ser considerada pronta para impressão. Pode recusar malha de origem aberta. Compare no histórico, reverta selecionando R1. Se qualquer bloqueio de região estiver ativo, as operações de modificação são recusadas por segurança; a geração da peça isolada continua permitida.

## Adaptação de imagem com referência de inspiração (opcional, experimental)

Execute `INSTALAR_REFERENCIA.cmd` dentro da pasta extraída após revisar as licenças. Cria venv isolado em `D:\Forja\engines\reference-edit`; não mexe no Hunyuan. Requer Python 3.11 instalado. Pesos são baixados na primeira operação com a caixa **Permitir download de pesos auxiliares** marcada. Não exige serviço pago. Após cache completo, desmarque para modo offline.

Envie recorte original e, opcionalmente, uma imagem de inspiração. Marque **Adaptar referência** e descreva a alteração desejada, incluindo o que preservar. O adaptador usa SD 1.5 img2img com strength 0,42, 40 passos, FP32 CPU, atenção fatiada; o IP-Adapter SD15 condiciona a imagem complementar com escala 0,35. A imagem resultante é uma candidata, não uma garantia de preservação de estilo ou anatomia. É uma geração 2D anterior à reconstrução 3D, não edição direta dos latentes do Hunyuan. A peça candidata é exibida com a imagem efetivamente usada. A resolução 512x512 é a resolução nativa escolhida para essa etapa 2D, não a resolução da malha. Pode levar muito tempo e pode atingir proteção de RAM; não testado na GTX 1050/Windows. Nenhuma redução automática de qualidade da malha foi adicionada.

## Rig visual experimental

Configure um modelo Ollama com capacidade `vision` (confira `ollama show <modelo>`; o modelo precisa estar instalado e serviço acessível). Não assume que MiMo suporta visão. **Auto-rig visual** renderiza a malha de frente com câmera ortográfica, consulta o Ollama para obter landmarks normalizados em JSON, valida limites e usa uma busca geométrica para estimar profundidade. Cria armature com 17 ossos, pesos normalizados por distância a segmentos ósseos e um clip de teste de flexão. Exporta GLB com skin e animação e um .blend no diretório da tarefa (caminho no log). Não é UniRig, não é ajuste semântico de dedos ou capa, não gera IK nem garante articulações corretas. Arma e capa podem receber pesos errados. O clip de teste permite perceber isso. O Workbench pode depender da compatibilidade gráfica do Blender mesmo em modo headless. O trabalho pesado é serializado; a consulta Ollama pede descarregamento após uso, sem garantia de liberação imediata de toda a memória.

## Validação

```powershell
cd D:\Forja
.\runtime\Scripts\python.exe .\atualizacao08\test_production.py --root D:\Forja -v
.\runtime\Scripts\python.exe .\atualizacao08\VALIDAR_PRODUCAO.py --blender "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
```

O segundo usa malhas sintéticas exclusivamente como fixtures de teste e não altera projetos. Testa limpeza local, separação, projeção e render. Não valida inferência, corte regional, rig ou qualidade visual. Logs em `validation\production08_*`.

## Repositórios e escopo real

- Hunyuan3D-2: https://github.com/Tencent-Hunyuan/Hunyuan3D-2 — reutiliza o motor existente, sem alterar código adaptativo.
- Diffusers: https://github.com/huggingface/diffusers — API real StableDiffusionImg2ImgPipeline e IP-Adapter. Licença Apache-2.0 para a biblioteca; pesos têm condições independentes.
- IP-Adapter: https://github.com/tencent-ailab/IP-Adapter ; pesos https://huggingface.co/h94/IP-Adapter — revisar licença antes de baixar.
- SD 1.5: https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5 — revisar licença CreativeML Open RAIL-M e termos da página antes de baixar.
- Blender: https://github.com/blender/blender — operações por API Python no processo externo; Blender GPL, nenhum binário redistribuído.
- UniRig: https://github.com/VAST-AI-Research/UniRig — documentação recomenda GPU CUDA com 8 GB ou mais para geração. Não integrado.
- Hunyuan Paint 2.1: https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1 — documentação recomenda 21 GB VRAM para pintura. Não integrado.
- P3-SAM / X-Part: https://github.com/Tencent-Hunyuan/Hunyuan3D-Part — pesquisa para segmentação semântica; não integrado.
- VoxHammer / VecSet-Edit — edição generativa direta permanece pendente. Não confundida com geração de uma peça independente.

Não inclui pesos de terceiros. A aplicação não instala esses repositórios pesados automaticamente nem cobra créditos. A impressão articulada final, fusão inteligente de regiões, texturização PBR generativa, segmentação semântica, skinning mecânico por peças, animação com IK, e otimização geral permanecem pendentes. A oficina 0.7 continua disponível.
