<div align="center">

<!-- FORJA_COVER_BEGIN -->
<img src="reference/referencia-svartalfheim.webp" alt="Svartalfheim — referência visual do projeto" width="760">
<!-- FORJA_COVER_END -->

# SVARTALFHEIM / FORJA 3D

**Uma bancada de reconstrução 3D local para Windows.**

`0.8 EXP` &nbsp;·&nbsp; `CPU-first` &nbsp;·&nbsp; `GLB / Blender`

[Download do código-fonte](https://github.com/itsMiguelMatos/Svartalfheim/archive/refs/heads/main.zip) &nbsp; / &nbsp; [Instalação](#instalação) &nbsp; / &nbsp; [Motores](#motores) &nbsp; / &nbsp; [Issues](https://github.com/itsMiguelMatos/Svartalfheim/issues)

</div>

## De onde veio o FORJA

Comecei o FORJA porque queria transformar os conceitos dos meus personagens em modelos 3D sem precisar construir cada volume do zero. Meu computador não é uma estação de trabalho: tenho uma GTX 1050, aproximadamente 20 GB de RAM e um i7-7700HQ. Ainda assim, consigo trabalhar no Blender. O que me interessava era saber até onde essa máquina também poderia ir na etapa anterior, a reconstrução.

Não precisava de uma malha em tempo real. Se o processamento levasse duas horas enquanto eu fazia outras coisas, mas me devolvesse uma geometria que economizasse trabalho manual, já faria sentido.

Foi daí que surgiu a proposta do Svartalfheim: reunir motores de reconstrução existentes em uma aplicação desktop, gerenciar o custo de executá-los localmente e manter o resultado sob controle de quem está modelando. A intenção é chegar mais cedo à etapa em que o artista realmente precisa intervir.

## Atos: uma imagem, 1h58 de processamento

<!-- FORJA_CASE_BEGIN -->
<img src="reference/referencia-svartalfheim.webp" alt="Referência conceitual do projeto Svartalfheim" width="720">
<!-- FORJA_CASE_END -->

No meu primeiro teste com Atos, um personagem mecânico com armadura, capa e lança, usei **somente a imagem frontal**, apesar de ter outras referências do personagem. Deixei a reconstrução rodando por **1 hora e 58 minutos** enquanto fazia outras coisas no computador.

<table>
<tr>
<td width="25%" align="center"><h3>01</h3>imagem de entrada</td>
<td width="25%" align="center"><h3>01:58</h3>tempo observado</td>
<td width="25%" align="center"><h3>434.578</h3>triângulos</td>
<td width="25%" align="center"><h3>7,5 MB</h3>arquivo GLB</td>
</tr>
</table>

| Registro da execução | Configuração |
|:--|:--|
| Motor | Hunyuan3D-2 Mini |
| Processador | Intel Core i7-7700HQ |
| Memória | Aproximadamente 20 GB |
| GPU presente | NVIDIA GTX 1050, 4 GB de VRAM |
| Inferência | CPU / FP32 |
| Saída | GLB, sem textura generativa |

Os números acima são de um teste de desenvolvimento no meu computador, não de um benchmark comparativo. A GTX 1050 estava presente na máquina, mas o modelo foi executado na CPU.

O que mais me ajudou foi chegar ao Blender com a silhueta e os volumes principais já construídos. O resultado ainda precisava de trabalho nas mãos, nas placas do peitoral, nos ombros e na coluna mecânica. Mesmo assim, foi muito mais prático partir daquela malha do que começar a modelar o personagem inteiro do zero.

<!-- FORJA_WORKBENCH_BEGIN -->
<!-- FORJA_WORKBENCH_END -->

## Uma referência ou quatro

O aplicativo recebe PNG, JPEG e WebP. Para uma reconstrução simples, basta carregar a frente. Quando o projeto exige uma descrição espacial mais completa, a interface oferece quatro posições independentes:

<table>
<tr><th>Frente</th><th>Costas</th><th>Esquerda</th><th>Direita</th></tr>
<tr><td>Silhueta principal e proporções</td><td>Volume posterior e peças ocultas</td><td>Profundidade e perfil lateral</td><td>Assimetrias e volumes do outro lado</td></tr>
</table>

<!-- FORJA_VIEWS_BEGIN -->
<!-- FORJA_VIEWS_END -->

A diferença é o motor escolhido. O Hunyuan Mini utiliza apenas a frente. O adaptador Hunyuan MV envia de fato as imagens independentes ao modelo multivista e exige pelo menos duas, incluindo a frontal. As quatro vistas podem reduzir ambiguidades, mas não garantem uma reconstrução idêntica à referência. O fluxo MV ainda precisa de testes de qualidade e memória no hardware de desenvolvimento; o teste de Atos acima não foi multivista.

### Da reconstrução ao Blender

1. Crie um projeto e carregue a imagem frontal; adicione outras vistas caso vá usar o Hunyuan MV.
2. Escolha o motor e o perfil de reconstrução. Na primeira execução, permita o download de arquivos auxiliares se necessário.
3. Clique em **Reconstruir imagem**. A janela acompanha o log do subprocesso e mantém a revisão gerada no projeto.
4. Inspecione a malha na viewport, compare com as referências e exporte o GLB original.
5. Importe o arquivo no Blender ou abra a oficina pelo próprio FORJA, se tiver configurado o Blender.

<!-- FORJA_BLENDER_BEGIN -->
<!-- FORJA_BLENDER_END -->

A reconstrução e a exportação GLB original não exigem Blender nem Ollama. As outras exportações, a edição geométrica e as ferramentas de oficina dependem do Blender. No Blender é possível trabalhar sobre a malha, refazer a topologia, acertar articulações, criar UV e materiais ou preparar peças para impressão.

## Motores

O FORJA não é um novo modelo neural treinado do zero. O trabalho está na integração dos motores, no gerenciamento da execução e no fluxo entre uma referência e uma malha editável.

| Motor | Entrada | Resultado pretendido | Situação no FORJA |
|:--|:--|:--|:--|
| [Hunyuan3D-2 Mini](https://huggingface.co/tencent/Hunyuan3D-2mini) | Uma imagem | Geometria | **Testado no caso Atos** |
| [Hunyuan3D-2 MV](https://huggingface.co/tencent/Hunyuan3D-2mv) | 2 a 4 vistas | Geometria multivista | Adaptador implementado; experimental em CPU |
| [TripoSR](https://github.com/VAST-AI-Research/TripoSR) | Uma imagem | Malha com cores por vértice | Adaptador CPU; validação pendente |
| [Stable Fast 3D](https://github.com/Stability-AI/stable-fast-3d) | Uma imagem | Malha com atlas UV e textura | Adaptador CPU experimental |
| [SPAR3D](https://github.com/Stability-AI/stable-point-aware-3d) | Uma imagem | Reconstrução condicionada por pontos e textura | Adaptador CPU experimental |
| [Modelado CLI](https://github.com/alegauss/modelado) | Uma imagem | GLB via executável externo | Depende da versão instalada |

Os modelos são instalados separadamente. A presença no menu significa que há um adaptador, não que todos os pesos ou dependências estejam presentes. O Hunyuan MV pode ultrapassar 20 GB de RAM. Hunyuan Mini é o ponto de partida que consegui demonstrar em hardware modesto.

## O que acontece com a memória

A escolha de CPU no Hunyuan Mini não serve para ganhar uma corrida contra uma GPU dedicada. Serve para permitir que a reconstrução aconteça quando não existe VRAM suficiente para o caminho habitual.

O código de [inferência](backend/hunyuan_run.py) separa o carregamento do condicionador de imagem, do modelo de difusão DiT e do VAE. Os pesos são lidos por componente com Safetensors, convertidos para FP32 e carregados sob demanda. O condicionador é liberado após a codificação; antes da extração da superfície, o modelo de difusão é liberado e o VAE é carregado. A liberação efetiva depende das referências e do alocador de memória do ambiente.

| Decisão de implementação | Por que existe |
|:--|:--|
| Execução CPU e limite de 3 threads de cálculo | Evita exigir uma GPU moderna e reduz disputa por CPU. Não é um teto rígido de utilização. |
| Extração em blocos de 2.048, 512 ou 256 | O Hunyuan Mini ajusta o lote de consultas ao volume com base na RAM disponível antes da extração, sem reduzir automaticamente a grade escolhida. |
| Marching cubes | Converte o campo volumétrico do modelo em uma superfície triangular que pode ser exportada. |
| Monitoramento de RAM e memória comprometível | O serviço usa psutil e, no Windows, GlobalMemoryStatusEx. Interrompe a etapa se a reserva mínima for atingida. |
| Um worker para as operações pesadas do aplicativo | Evita carregar vários motores simultaneamente. |
| Ambientes Python isolados | Reduz conflito entre dependências de motores distintos. |
| Viewport renderizada quando necessária | O Three.js não precisa redesenhar toda a cena continuamente quando ela está parada. |

A otimização de memória atualmente implementada no Mini busca tornar a execução viável sem diminuir silenciosamente o perfil selecionado. Ainda não medi equivalência numérica entre todos os tamanhos de bloco nem um ganho percentual de velocidade. A paginação gerenciada automaticamente em armazenamento externo, a retomada de inferência e um escalonador de recursos mais sofisticado estão entre as próximas etapas, não são recursos já entregues.

### Perfis disponíveis

| Perfil | Hunyuan Mini / MV | TripoSR / Modelado | SF3D / SPAR3D |
|:--|:--|:--|:--|
| Econômico | 25 passos, grade 256 | Grade 192 | Textura 512 px |
| Equilibrado | 50 passos, grade 320 | Grade 256 | Textura 1024 px |
| Máximo | 70 passos, grade 384 | Grade 384 | Textura 2048 px |

Os perfis de textura não representam uma resolução geométrica. Um perfil maior não é garantia de uma malha melhor para todo objeto.

## Por que usar esta bancada?

Em vez de vender créditos por geração, o FORJA utiliza os motores instalados no computador. Uma vez preparados os pesos e caches necessários, é possível tentar inferência offline. O projeto mantém revisões GLB, referências e logs no diretório local. É uma diferença de fluxo de trabalho, não uma afirmação de que a reconstrução seja sempre mais rápida ou melhor do que um serviço comercial.

| Situação | Como o FORJA aborda |
|:--|:--|
| Tenho uma máquina modesta | Rota CPU demonstrada com Hunyuan Mini; aceito processamento mais longo. Outros motores podem exigir mais recursos. |
| Quero trocar de motor | Escolho um adaptador na mesma bancada, com ambiente separado. |
| Quero continuar no Blender | Recebo um GLB real, sem depender do preview de um site. |
| Uma correção piorou o modelo | Posso selecionar uma revisão anterior, sem regenerar a base. |
| Quero experimentar novas peças | Gero uma candidata separada, inspeciono e só então decido aplicar. |

## Instalação

O repositório é público. Qualquer pessoa pode baixar o código, sujeito aos termos dos respectivos componentes. Esta é uma versão de desenvolvimento, anterior à 1.0, não um instalador comercial pronto.

**Requisitos:** Windows x64, [Python 3.11 x64](https://www.python.org/downloads/) com o launcher `py`, [Git for Windows](https://git-scm.com/download/win), [Node.js LTS](https://nodejs.org/) e [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Alguns motores podem exigir ferramentas de compilação adicionais. Reserve espaço para os pesos e ambientes Python. [Blender](https://www.blender.org/download/) e [Ollama](https://ollama.com/) são opcionais.

Mantenha o checkout em uma pasta diferente do diretório de dados para evitar conflitos com os clones dos motores. Em PowerShell:

```powershell
git clone https://github.com/itsMiguelMatos/Svartalfheim.git
cd Svartalfheim

# Pode usar outra unidade ou pasta, inclusive se nao houver D:
$env:FORJA_HOME = "$env:LOCALAPPDATA\Forja"

# Instala o ambiente desktop; abre pelo codigo-fonte
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install.ps1 -NoBuild
.\MOTORES.cmd
.\ABRIR.cmd
```

No menu de motores, comece pela opção **3 — Hunyuan3D Mini**, após ler e aceitar a licença. Os downloads iniciais podem ser grandes. Mantenha a mesma variável `FORJA_HOME` ao abrir o aplicativo em outra sessão; o padrão dos scripts, se não for definida, continua sendo `D:\Forja`.

`INSTALAR.cmd` também permite compilar o executável localmente. O empacotamento da versão 0.8 e a instalação limpa ainda precisam de validação completa no Windows. Para utilizar a versão em desenvolvimento, prefira a abertura pelo código-fonte indicada acima.

Se já possuir um FORJA instalado, não apague os projetos, o banco SQLite, os pesos ou o runtime. Configure `FORJA_HOME` para o diretório existente.

## Por dentro do projeto

| Componente | Tecnologia e responsabilidade |
|:--|:--|
| [desktop/](desktop/) | Three.js, JavaScript e WebView2: inspeção da malha, câmera, seleção e comparação. |
| [desktop.py](desktop.py) / [proto/](proto/) | PyWebView, gRPC e Protocol Buffers: bridge local, token de sessão e stream de eventos. |
| [backend/service.py](backend/service.py) | Python, SQLite e psutil: projetos, revisões, validação GLB, cancelamento e monitoramento. |
| [backend/engines.py](backend/engines.py) | Contratos de execução por motor e perfis. |
| [backend/hunyuan_run.py](backend/hunyuan_run.py) | PyTorch, Safetensors, rembg e pipeline Hunyuan: geração de geometria. |
| [backend/production.py](backend/production.py) | Candidatas regionais, orquestração de operações e referências. |
| [backend/production_blender.py](backend/production_blender.py) | API Python do Blender: operações geométricas, projeção e rig experimental. |
| [backend/agent.py](backend/agent.py) | Ollama local: propostas estruturadas, validadas antes de aplicar. |

O serviço recebe a operação por RPC local, inicia o motor como subprocesso e acompanha seu log. A saída só entra no histórico depois de passar pela validação estrutural do GLB. A revisão original não precisa ser regravada para testar uma edição. A reconstrução usa os modelos de origem; o FORJA não inventa uma malha de fallback quando a inferência falha.

## O que estou trabalhando agora

A versão 0.8 já me permitiu reconstruir e aproveitar geometria no Blender. Estou trabalhando nas atualizações de refinamento regional, gerenciamento de recursos e separação de peças. Não considero a malha automaticamente pronta para animação ou fabricação.

A reconstrução regional atual gera uma peça independente com Hunyuan Mini e permite tentar um corte e alinhamento. A projeção de cores é aproximada; o auto-rig visual usa landmarks do Ollama e pesos por distância. Ainda falta melhorar a fusão de malhas, a segmentação semântica, o rig de peças mecânicas, mãos, articulações e materiais PBR. O filtro de lapidação conservadora também pode rejeitar regiões sem vértices elegíveis.

O foco da próxima etapa é poder executar trabalhos longos com menos pressão de memória, preservar qualidade e dar ao usuário mais controle de CPU, RAM e armazenamento. Quero que a ferramenta consiga aproveitar uma máquina potente sem impedir o uso de uma mais simples.

[Documentação de produção](docs/production.md) · [Arquitetura](docs/development/architecture.md) · [Testes](docs/development/validation.md)

## Projetos de origem

| Projeto | Uso no FORJA |
|:--|:--|
| [Tencent Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) | Reconstrução por difusão, Mini e MV. Uma cópia do código do motor está no repositório; pesos são baixados separadamente. |
| [VAST-AI Research / TripoSR](https://github.com/VAST-AI-Research/TripoSR) | Motor alternativo de imagem para geometria. |
| [Stable Fast 3D](https://github.com/Stability-AI/stable-fast-3d) e [SPAR3D](https://github.com/Stability-AI/stable-point-aware-3d) | Alternativas com textura. |
| [Modelado](https://github.com/alegauss/modelado) | Compatibilidade com o CLI externo. |
| [Hugging Face Diffusers](https://github.com/huggingface/diffusers) e [IP-Adapter](https://github.com/tencent-ailab/IP-Adapter) | Adaptação opcional de referência 2D antes de reconstruir uma peça. |
| [Blender](https://github.com/blender/blender), [Three.js](https://github.com/mrdoob/three.js), [Ollama](https://github.com/ollama/ollama) | Edição, visualização e assistência local. |
| [PyTorch](https://github.com/pytorch/pytorch), [Safetensors](https://github.com/huggingface/safetensors), [gRPC](https://github.com/grpc/grpc), [PyWebView](https://github.com/r0x0r/pywebview) | Infraestrutura de execução e aplicação. |

Os créditos dos modelos e bibliotecas pertencem aos respectivos autores. Consulte [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) e as licenças originais de código e pesos; nem todos os modelos permitem os mesmos usos. O acesso público ao repositório não implica uma licença irrestrita de redistribuição.

---

Desenvolvido por [Miguel Matos](https://github.com/itsMiguelMatos) · Svartalfheim / FORJA 3D.
