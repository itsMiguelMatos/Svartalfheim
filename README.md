<!-- FORJA_COVER_BEGIN -->
<div align="center">
<img src="docs/media/forja-cover.webp" alt="FORJA 3D / Svartalfheim — capa oficial" width="100%">
<sub>Arte de apresentação. A contagem ilustrativa da capa não é a medição da revisão R1 descrita abaixo.</sub>
</div>
<!-- FORJA_COVER_END -->

<div align="center">

# SVARTALFHEIM / FORJA 3D

**Da referência 2D à geometria que posso trabalhar no Blender.**

Windows x64 · v0.8 EXP · Inferência local · CPU-first

[Baixar código-fonte](https://github.com/itsMiguelMatos/Svartalfheim/archive/refs/heads/main.zip) &nbsp; | &nbsp; [Caso Atos](#atos--uma-imagem) &nbsp; | &nbsp; [Engenharia](#engenharia-do-forja) &nbsp; | &nbsp; [Instalação](#instalação)

</div>

## Por que estou desenvolvendo o FORJA

A ideia nasceu durante a modelagem dos personagens de um projeto meu. Eu tinha referências dos conceitos e sabia o que queria terminar no Blender, mas não queria repetir toda a construção dos volumes, proporções, capa, armadura e acessórios a partir de uma malha vazia.

Também não tenho uma estação de trabalho dedicada à IA. Meu computador precisa continuar servindo para estudar, desenvolver outros projetos e organizar arquivos. Por isso, em vez de tratar a reconstrução como um problema que precisa de uma resposta em segundos, comecei tratando memória e tempo como recursos de engenharia.

Hoje o FORJA já consegue transformar uma referência em um GLB que posso editar. Ainda não é a experiência rápida e prática que quero entregar na versão 1.0. O que me interessa agora é partir de uma base que funciona e evoluí-la com motores de IA, engenharia de software e ferramentas de modelagem que façam sentido juntas.

## Atos / uma imagem

<!-- FORJA_CASE_BEGIN -->
<table>
<tr><th width="30%">Entrada: frente</th><th width="40%">Reconstrução real</th><th width="30%">Costas inferidas</th></tr>
<tr><td><img src="docs/media/atos-input.webp" alt="Recorte da referência frontal de Atos" width="100%"></td><td><img src="docs/media/atos-front.webp" alt="Malha real de Atos sem textura" width="100%"></td><td><img src="docs/media/atos-back.webp" alt="Vista posterior da mesma reconstrução" width="100%"></td></tr>
<tr><td><sub>Recorte frontal fornecido pelo autor; a única vista importada está registrada na captura da bancada abaixo.</sub></td><td><sub>GLB gerado, antes do acabamento.</sub></td><td><sub>Geometria estimada sem referência posterior.</sub></td></tr>
</table>
<!-- FORJA_CASE_END -->

<table>
<tr><td align="center" width="25%"><strong>01</strong><br>referência frontal</td><td align="center" width="25%"><strong>1h 58min</strong><br>tempo relatado</td><td align="center" width="25%"><strong>434.578</strong><br>triângulos em R1</td><td align="center" width="25%"><strong>7,5 MB</strong><br>GLB em R1</td></tr>
</table>

O Atos é um personagem mecânico com armadura, lança e capa. Usei apenas a frente para reconstruí-lo; as costas e laterais não foram fornecidas ao motor. A geometria posterior, portanto, precisou ser inferida pelo próprio modelo.

Enquanto a reconstrução rodava, fui organizar pastas e trabalhar nos meus projetos da faculdade. O tempo de espera não virou duas horas de trabalho manual ou duas horas em que precisei ficar olhando para o computador. Quando abri a malha no Blender, já tinha um ponto de partida para o personagem inteiro.

A mão ainda precisava de correção, o peitoral tinha regiões amassadas e as placas não apresentavam todo o detalhamento que eu queria. Mas eu já podia concentrar o esforço nessas partes, em vez de começar pelo corpo, silhueta e volumes principais. Foi aí que percebi a utilidade real do projeto.

<!-- FORJA_WORKBENCH_BEGIN -->
<p align="center"><img src="docs/media/workbench.webp" alt="Captura real da bancada: somente Frente preenchida, R1 Hunyuan Mini / Equilibrado, 434.578 triângulos e 0 texturas" width="100%"></p>
<sub>Captura histórica da revisão R1. As demais referências estão vazias; o menu de motores foi fotografado depois da geração. A etiqueta da revisão registra Equilibrado.</sub>
<!-- FORJA_WORKBENCH_END -->

### A máquina que usei

<table>
<tr><td width="50%"><strong>Intel Core i7-7700HQ</strong><br><sub>4 núcleos / 8 threads; inferência configurada para CPU</sub></td><td><strong>GeForce GTX 1050</strong><br><sub>4 GB de VRAM; não utilizada para a inferência Hunyuan deste caso</sub></td></tr>
<tr><td><strong>19,91 GiB de RAM</strong><br><sub>Memória física total registrada no desenvolvimento</sub></td><td><strong>18.944 MB de paginação alocada</strong><br><sub>2.560 MB em C: e 16.384 MB em D: no registro de configuração do Windows</sub></td></tr>
<tr><td><strong>6,18 GiB livres</strong><br><sub>Uma leitura de RAM durante os testes de configuração, não média da execução</sub></td><td><strong>CPU / FP32</strong><br><sub>Hunyuan3D-2 Mini; geometria sem textura generativa</sub></td></tr>
</table>

<!-- FORJA_RESOURCES_BEGIN -->
<table>
<tr><th width="45%">Memória física · registro de desenvolvimento</th><th>Paginação do Windows · capacidade alocada</th></tr>
<tr><td><img src="docs/media/ram-snapshot.webp" alt="19,91 GiB RAM total, 6,18 GiB disponíveis, 68,9% em uso" width="100%"></td><td><img src="docs/media/pagefile-snapshot.webp" alt="Pagefile C: 2560 MB, D: 16384 MB" width="100%"></td></tr>
</table>
<sub>Capturas de diagnóstico recortadas para preservar apenas os dados relevantes. Não são medições contínuas de utilização durante a inferência.</sub>
<!-- FORJA_RESOURCES_END -->

A paginação foi configurada no Windows durante o desenvolvimento; o FORJA não acrescentou memória física à máquina. As leituras de RAM, CPU e disco mostradas neste estudo são instantes isolados, não um gráfico de utilização ao longo das 1h58. O tempo é meu relato da experiência, não uma promessa para outros computadores.

### Como reproduzir com o perfil Econômico

| Campo | Escolha |
|:--|:--|
| Referências | Preencha apenas **Frente**; deixe as outras três vazias. |
| Motor | Hunyuan3D-2 Mini |
| Perfil | Econômico |
| Difusão | 25 passos |
| Extração | Grade 256, consultas em lotes adaptados à RAM |
| Saída | GLB original, sem textura generativa |

Crie um projeto, importe a imagem frontal, selecione o motor e o perfil, e clique em **Reconstruir imagem**. Na primeira execução, habilite o download auxiliar se necessário. Quando a revisão aparecer, examine frente, costas e laterais, compare com a imagem e exporte o GLB.

**Nota de registro:** o exemplo de utilização acima ensina o Econômico. A captura histórica disponível da revisão R1 de 434.578 triângulos está etiquetada como Hunyuan Mini / Equilibrado. Não atribuo essa contagem nem o tempo relatado a um benchmark comprovado do perfil Econômico sem um log correspondente.

### Acabamento no Blender

<!-- FORJA_BLENDER_BEGIN -->
<table>
<tr><td width="55%"><img src="docs/media/blender-workshop.webp" alt="Atos no Blender com painel FORJA" width="100%"></td><td><strong>Continuação do trabalho.</strong><br>Malha de reconstrução aberta no Blender. O foco passa para a topologia, placas, detalhes e articulações.</td></tr>
<tr><td><img src="docs/media/blender-detail.webp" alt="Detalhe real da malha de Atos" width="100%"></td><td><strong>Inspeção de perto.</strong><br>As mãos e a armadura ainda precisam de refinamento; a captura não simula acabamento.</td></tr>
<tr><td><img src="docs/media/decoding-log.webp" alt="Registro de progresso da decodificação volumétrica" width="65%"></td><td><strong>Trabalho em execução.</strong><br>Log de consultas durante o volume decoding. A estimativa exibida não é medição do tempo total.</td></tr>
</table>
<!-- FORJA_BLENDER_END -->

Para abrir a oficina, configure o executável do Blender em Motores e selecione uma revisão. Também é possível importar o GLB diretamente no Blender. A malha gerada é a matéria-prima para o acabamento, não uma afirmação de que já exista topologia de produção, rig aprovado ou um modelo pronto para impressão.

## Uma referência ou quatro

A interface permite carregar de forma independente a frente, as costas, o lado esquerdo e o direito do mesmo objeto. Não é necessário preencher todas as posições.

<!-- FORJA_VIEWS_BEGIN -->
<p align="center"><img src="docs/media/atos-turnaround.webp" alt="Estudo conceitual do Atos em diferentes ângulos" width="100%"></p>
<sub>Material conceitual em múltiplos ângulos, não um teste de reconstrução MV. No caso acima apenas uma vista foi enviada.</sub>
<!-- FORJA_VIEWS_END -->

O Mini trabalha apenas com a frente. O Hunyuan MV recebe de duas a quatro imagens, incluindo a frontal. As referências chegam ao modelo em um manifesto com as chaves `front`, `back`, `left` e `right`. Assim, o multivista pode usar informação que não existe em uma única fotografia, em vez de depender exclusivamente da inferência de volumes ocultos.

As imagens devem representar o mesmo objeto, com proporções e pose coerentes. Quatro imagens inconsistentes podem prejudicar o resultado. O Atos demonstrado nesta página foi reconstruído a partir de uma única vista; ainda estou validando a rota MV, que pode exigir mais RAM.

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

## Engenharia do FORJA

O ponto de partida foi um problema de sistemas: **o conjunto de pesos, tensores e buffers de uma reconstrução pode ser maior do que a memória que posso dedicar a ela**. Não preciso manter todos esses componentes disponíveis o tempo todo, nem reconstruir um personagem em 60 quadros por segundo. Preciso calcular as etapas corretas, preservar a saída e manter a máquina utilizável.

### 01 / Memória como recurso de execução

<p align="center"><img src="docs/media/memory-lifecycle.svg" alt="Ciclo de vida dos componentes Hunyuan Mini, limiares de memória e lotes de extração" width="100%"></p>

O Hunyuan Mini tem três componentes com responsabilidades distintas: o condicionador que codifica a imagem, o DiT (Diffusion Transformer) que produz a representação latente e o VAE que decodifica essa representação em um campo de geometria. A implementação em [backend/hunyuan_run.py](backend/hunyuan_run.py) usa `LazyPart` e `StagedPipeline` para carregar os componentes sob demanda, liberar referências aos componentes que já cumpriram sua função e reaproveitar o pipeline original da Tencent.

O checkpoint é lido com Safetensors por prefixos de parâmetros; o módulo é instanciado na CPU e convertido para FP32. Ao liberar um componente, o código remove sua referência e chama o coletor de lixo. Isso reduz a necessidade de manter vários modelos residentes; não significa que o alocador devolva imediatamente todos os bytes ao sistema.

A política procura diminuir o pico de memória sem reduzir a qualidade escolhida pelo usuário. A extração consulta a RAM disponível uma vez antes de começar e escolhe o tamanho do lote:

```python
free = psutil.virtual_memory().available / 1024**3
chunks = min(num_chunks, 256 if free < 3 else 512 if free < 5 else 2048)
```

Com menos RAM disponível, menos pontos são avaliados em cada lote. O número de passos de difusão e a grade permanecem os definidos pelo perfil. Isso é processamento em blocos, não decimação da malha. Lotes menores podem custar mais tempo; a equivalência numérica entre diferentes tamanhos ainda precisa ser medida.

<details>
<summary><strong>Por que diminuir o lote não é o mesmo que diminuir a resolução?</strong></summary>

Uma grade volumétrica descreve as posições onde o campo é avaliado; o lote define quantas consultas são feitas de uma vez. Por exemplo, uma grade de 256 tem aproximadamente 16,8 milhões de posições cúbicas na escala conceitual de 256³, enquanto 384 tem aproximadamente 56,6 milhões. A implementação upstream pode incluir pontos de borda adicionais e estratégias hierárquicas, portanto esses valores não são a contagem real de iterações.

Trocar 2.048 por 512 consultas por lote muda o tamanho de uma unidade de trabalho, não a grade do perfil. Trocar 384 por 256, por outro lado, altera a discretização espacial. São decisões diferentes. O tempo e a memória reais dependem também da atenção, dos pesos, dos buffers e do algoritmo do decodificador.

</details>

### 02 / Memória virtual, paginação e proteção do computador

A paginação do Windows permite que páginas de memória elegíveis sejam mantidas em armazenamento quando necessário. Ela aumenta a capacidade de memória comprometida que o sistema pode sustentar, mas o armazenamento é mais lento que RAM e não substitui VRAM dedicada.

No meu ambiente de desenvolvimento, o Windows tinha um pagefile de 2.560 MB em C: e outro de 16.384 MB em D:. A configuração foi manual. A consulta do arquivo de paginação mostrava capacidade alocada, não prova de que a reconstrução tenha usado todos aqueles bytes.

O serviço em [backend/service.py](backend/service.py) diferencia dois problemas:

| Limite | Ação no código |
|:--|:--|
| RAM disponível antes de uma tarefa | A operação pesada não começa se houver menos de 3 GiB disponíveis. |
| RAM física disponível durante o Hunyuan, no Windows | Interrupção se a reserva cair abaixo de 1,5 GiB. |
| Memória comprometível disponível no Windows | Interrupção abaixo de 3 GiB, consultando GlobalMemoryStatusEx. |
| Outros subprocessos monitorados | Interrupção abaixo de 2,5 GiB de RAM disponível. |

Esses valores são limites de segurança, não uma alocação garantida nem um teto rígido de consumo do processo. A verificação é periódica, então picos ainda podem ocorrer. O objetivo é evitar continuar uma tarefa pesada quando a máquina se aproxima de uma condição crítica.

A próxima evolução que quero implementar é uma camada de offload explícito para disco: escolher armazenamento interno ou externo, guardar intermediários e carregar apenas o bloco necessário. Isso exige uma política de espaço livre, integridade de arquivos, recuperação de desconexão, prioridades de I/O e checkpoints. Não é suficiente aumentar automaticamente o pagefile, e um HD externo não vira uma placa de vídeo. Ainda não existe esse gerenciador automático no FORJA 0.8.

### 03 / Concorrência e responsividade

A interface e a inferência não executam no mesmo fluxo de trabalho. O serviço usa um `ThreadPoolExecutor(max_workers=1)` para serializar operações pesadas e inicia os motores como subprocessos, em ambientes próprios. O PyTorch usa três threads de cálculo e uma de interop na rota Hunyuan; as variáveis OMP e MKL também são configuradas pelo adaptador.

Isso deixa outros recursos disponíveis para o sistema, mas não representa uma garantia de CPU ociosa, nem um limitador de percentual para toda a árvore de processos. No caso Atos, consegui trabalhar em tarefas leves durante a reconstrução. Em máquinas com menos RAM ou armazenamento mais lento, a experiência pode ser diferente.

Quando a tarefa termina, seu subprocesso encerra e o sistema operacional recupera os recursos do processo. O cancelamento também tenta encerrar sua árvore de filhos. Hoje não há retomada no meio da inferência: as revisões concluídas são preservadas, mas uma geração interrompida pode precisar começar novamente.

A interface consulta CPU, RAM disponível e espaço em disco aproximadamente a cada 1,2 segundo. A viewport renderiza quando há mudanças, evitando redesenhar desnecessariamente uma cena parada. A inspeção interativa não precisa rodar o modelo neural de reconstrução novamente.

### 04 / Comunicação e divisão de responsabilidades

| Fronteira | Implementação | Motivo |
|:--|:--|:--|
| Interface / processo desktop | [Three.js e JavaScript](desktop/), [PyWebView / WebView2](desktop.py) | Câmera, comparação, importação e seleção sem uma engine de jogo ou um servidor web externo. |
| Desktop / serviço | [gRPC e Protocol Buffers](proto/forja.proto) | RPC em loopback com token de sessão, chamadas de comando e stream de eventos. |
| Serviço / motores | [Adaptadores](backend/engines.py), subprocessos, venv por motor | Isola dependências incompatíveis e permite selecionar modelos diferentes na mesma aplicação. |
| Serviço / persistência | [SQLite e arquivos GLB](backend/service.py) | Configurações, projetos, referências, histórico e revisões reais; não depende de guardar a malha só em memória. |
| Serviço / Blender | [Scripts Python](backend/production_blender.py) | Operações de geometria e exportação delegadas a uma ferramenta apropriada. |
| Serviço / assistente | [Ollama](backend/agent.py) | Propostas estruturadas em JSON, com parâmetros validados e confirmação; não executa código arbitrário gerado pelo LLM. |

O núcleo usa a interface `Call` para comandos e `Watch` para eventos. O servidor escuta apenas em 127.0.0.1 e usa um token aleatório por sessão; não foi desenhado como um serviço público de rede. Os motores escrevem logs e resultados em pastas de trabalho. Uma nova revisão só é persistida após a saída GLB passar por verificações de cabeçalho, comprimento, buffers e existência de malha triangular.

O arquivo é copiado para uma revisão temporária e promovido com `os.replace`, enquanto o SQLite registra sua localização e revisão corrente. Isso preserva os arquivos anteriores; não é uma garantia de atomicidade distribuída entre banco e sistema de arquivos. A arquitetura é pensada para que uma falha de inferência não obrigue a descartar uma malha que já foi gerada.

### 05 / Da imagem à superfície

O motor prepara as imagens RGBA e pode remover o fundo com rembg. O condicionamento orienta a difusão; o VAE fornece o campo geométrico, e marching cubes extrai uma superfície triangular a partir desse campo. O FORJA usa a implementação upstream em vez de substituir uma reconstrução que falhou por uma forma fictícia.

| Perfil | Hunyuan Mini / MV | TripoSR / Modelado | SF3D / SPAR3D |
|:--|:--|:--|:--|
| Econômico | 25 passos / grade 256 | Grade 192 | Textura 512 px |
| Equilibrado | 50 passos / grade 320 | Grade 256 | Textura 1024 px |
| Máximo | 70 passos / grade 384 | Grade 384 | Textura 2048 px |

Esses parâmetros não são equivalentes entre motores. Uma textura maior não aumenta a resolução geométrica. O código usa uma seed fixa na rota Hunyuan, mas resultados idênticos entre diferentes versões, dispositivos e tamanhos de lote ainda não foram comprovados.

### 06 / Produção assistida, não apenas geração

Depois de reconstruir, o usuário pode abrir revisões, trabalhar sobre uma região, importar uma peça candidata ou continuar no Blender. O modo argila ajuda a avaliar forma sem distração de cor. A oficina inclui operações de reparo, separação, UV, escala e ferramentas experimentais de rig e conectores para impressão.

O fluxo regional usa uma seleção esférica e gera uma peça independente com Hunyuan Mini. A adaptação opcional usa Stable Diffusion 1.5 img2img e IP-Adapter para modificar a referência 2D antes de reconstruí-la. Um corte e alinhamento experimental podem inserir a candidata em nova revisão. Ainda não há fusão inteligente, segmentação semântica completa nem garantia de preservação de toda fronteira.

O auto-rig visual consulta o Ollama para estimar landmarks de uma renderização frontal e gera uma armature com 17 ossos e pesos por distância no Blender. É um ponto de partida; peças rígidas, dedos, armas, capa, pivôs e animações exigem verificação manual. A projeção de cor também não equivale a gerar texturas PBR completas.

[Documentação de produção](docs/production.md) · [Arquitetura](docs/development/architecture.md) · [Validação](docs/development/validation.md)

## O que a versão atual resolve, e o que quero mudar

O ganho que observei está no **tempo de trabalho humano**, não em alegar que a inferência CPU seja mais rápida que uma GPU moderna. Eu posso iniciar uma reconstrução, cuidar de outras tarefas e voltar para um modelo que já serve de base. Isso torna o FORJA útil para mim mesmo antes de ser uma aplicação madura.

| Em vez de… | A proposta do FORJA |
|:--|:--|
| Depender de uma GPU grande para o primeiro teste | Usar CPU quando possível e aceitar maior tempo de processamento. |
| Pagar créditos por cada tentativa | Executar motores localmente, respeitando as licenças e custos de hardware. |
| Recomeçar tudo ao testar uma alteração | Manter o GLB original e trabalhar em novas revisões. |
| Tratar um preview como o produto final | Exportar geometria editável e continuar a produção no Blender. |

Ainda estou trabalhando nas atualizações. Quero chegar a um serviço rápido e prático, não simplesmente tornar a espera aceitável. As próximas etapas envolvem medir os gargalos reais, comparar os motores sob o mesmo critério de qualidade, reduzir picos de memória, tornar o processamento interrompível e retomável, explorar offload em armazenamento externo, melhorar a reconstrução multivista e usar IA para editar regiões sem reconstruir tudo.

Num computador potente, quero utilizar a folga de recursos para reduzir tempo. Num computador mais fraco, quero oferecer um caminho mais lento que não descarte detalhes automaticamente. O objetivo é que o usuário escolha entre tempo, memória e qualidade com conhecimento do custo de cada operação. Essas melhorias estão em desenvolvimento; a versão atual ainda não tem um gerenciador completo de CPU, VRAM e disco nem benchmarks comparativos.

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
