# FORJA 3D 0.5 para Windows x64

Execute o instalador ou extraia todo o ZIP portátil e abra **FORJA 3D.exe**. O runtime Python, os módulos Three.js e a fonte Inter acompanham ambos. A janela usa o WebView2 do Windows. A escolha evita empacotar um segundo Chromium no computador de 20 GB. O backend e o cliente gRPC nativos ficam no processo desktop; Blender, Modelado e as consultas ao Ollama usam processos separados. O aplicativo abre sem terminal.

## Primeira abertura

1. Use **Verificar motores**. A bancada procura Blender no PATH e nas instalações usuais, e Modelado em `D:\Modelado\modelado-cli.exe`, na configuração antiga e na instalação por usuário. Em **Motores e projetos v0.4** há seletores nativos para ambos.
2. Para inspecionar o ensaio imediatamente, baixe o fonte com as evidências, extraia e use **Abrir GLB existente** com `evidencias/03-editada.glb`. A importação usa Blender para gerar uma cena editável e os quatro renders.
3. Para trabalhar desde a referência, clique **Svartalfheim**. Abra cada ângulo em **Recortar / máscara**. As máscaras traçadas para a prancha são sugestões. Corrija com os pincéis de exclusão e inclusão, confira o alinhamento e aprove. Um mesmo original pode receber outros recortes e rotações. O bloqueio de vista impede alterações até ser liberado.
4. Para uma base local baseada nas quatro vistas, marque a confirmação de calibração em cada uma e escolha **Silhuetas calibradas · CPU**. Para o caminho do seu Modelado, escolha **Modelado · DirectML**. A CLI recebe a frontal. As outras vistas orientam a crítica. A CLI instalada pode baixar pesos ausentes conforme seu próprio comportamento. Com os pesos instalados, a geração é local.
5. Selecione uma peça no modelo. Em uma malha fundida, **Separar região por dois pontos** recorta faces em toda a profundidade da seleção frontal. Inspecione também de perfil e pelas costas antes de bloquear. A nova peça mantém ID entre revisões. **Encaixar adereço de lança** usa um ponto clicado na superfície, uma direção no espaço Blender e o comprimento relativo à altura do personagem. Confira o encaixe nas quatro vistas.
6. Com Ollama ativo em `127.0.0.1:11434`, selecione o modelo instalado. A interface consulta tags e capacidades. Modelos de texto podem discutir métricas e a seleção. Um modelo vision pode descrever as referências, propor um brief, criticar renders e dirigir o ciclo. Clique **Usar como brief** para aprovar a descrição. As propostas do chat mostram valores e exigem **Aplicar proposta**. No refinamento automático o executor valida as operações sem executar código gerado.
7. O histórico troca a revisão corrente. O GLB original exporta materiais e hierarquia tal como estão na revisão. Formatos alternativos, redução de triângulos, limpeza e apoio no chão usam os conversores da v0.4 e podem achatar a hierarquia e converter materiais em cores por vértice.

## Uma imagem e vistas inferidas

A opção Zero123 exige uma instância ComfyUI dedicada em `127.0.0.1:8188`, iniciada pelo usuário com `--cpu`, checkpoint compatível já instalado e variável `FORJA_ZERO123` igual ao nome do arquivo exibido no carregador do ComfyUI. A sondagem verifica dispositivo, RAM disponível (mínimo de admissão de 10 GiB), nós nativos e nome do checkpoint. O botão exige frontal e brief aprovados. O adaptador envia a mesma imagem de identidade e condicionamento de câmera a cada ângulo, usa lote 1, verifica o histórico do prompt e solicita a liberação de modelos entre vistas. A segunda vista pode apresentar mudança de identidade. Revise cada saída. As vistas inferidas ficam fora das métricas independentes e da reconstrução por silhuetas. Essa integração ainda precisa de validação com um checkpoint real no Windows do usuário. O FORJA não instala ComfyUI nem baixa o checkpoint.

Com uma prancha ou quatro imagens independentes, o fluxo de aprovação funciona sem ComfyUI. Imagens da própria malha aparecem na comparação como renders.

## Recursos e versões

O agendador executa uma tarefa pesada de cada vez. Render de bancada é independente e continua a operar sobre a última revisão. Blender usa CPU com dois threads. O Ollama recebe `num_gpu=0` e `keep_alive=0`. O motor oferece DirectML, CPU e INT8 quando a CLI anuncia suporte. A reserva mínima de RAM é 4 GiB. Durante subprocessos a guarda de memória pode interromper o trabalho e preservar o checkpoint. VRAM dedicada vem do nvidia-smi quando presente. A sondagem de RAM e GPU se repete durante o uso. O comando **Pausar** deixa a etapa corrente alcançar seu checkpoint. **Retomar** reinicia a etapa incompleta. Cancelamento de uma consulta ao Ollama fecha o cliente local; o tempo para o servidor liberar o modelo depende do Ollama.

Para comparar, use a mesma orientação e escala nas máscaras e renders. O índice mensurável pondera IoU, correspondência de contorno, extensão global e cor visível. Pesos, limiar, ciclos e orçamento de tempo são editáveis. Uma piora no índice ou aumento de faces degeneradas pode descartar a tentativa. Falhas críticas apontadas na revisão semântica também impedem aceitação. A pontuação não certifica anatomia, materiais ou presença de cada placa. As tentativas descartadas permanecem no histórico de dados. A aprovação artística final é do usuário.

## Atualização da v0.4 e dados

Instale em separado. Os dados novos ficam em `%LOCALAPPDATA%\Forja3D\workspace` nos dois formatos de distribuição. A desinstalação preserva essa pasta. Para backup consistente, feche o aplicativo e copie a pasta inteira, incluindo SQLite e diretórios de projetos. **Importar pasta da v0.4** copia os arquivos `projetos/**/mesh.glb` para projetos novos e registra a localização antiga dos pesos e configuração do motor. Use uma vez por acervo para evitar cópias duplicadas. O diretório antigo continua utilizável pela v0.4. Configurações da antiga interface Tk e suas alternativas de geração ficam no aplicativo legado incluído no fonte.

Cada projeto possui originais, vistas, máscaras, GLBs, cenas Blender nativas e renders por revisão. O cache do Modelado guarda as oito entradas mais recentes e pode ser limpo por chave. A pasta `work` conserva logs de motor e o estágio de reconstrução. Para diagnóstico de inicialização consulte `%LOCALAPPDATA%\Forja3D\startup.log` e `desktop.log`. Requisitos externos do desktop: Windows x64 com WebView2 Runtime, .NET Framework compatível com WebView2/WinForms e drivers de vídeo. Binários sem assinatura Authenticode.

## Recompilar e testar

Use Python 3.12 e NSIS 3 no PATH. No diretório do fonte execute `py -3.12 build/package.py`. O build busca o Python embarcado 3.12.10 e as dependências fixadas. Verifica os hashes do runtime e dos wheels binários pré-compilados. O pequeno wheel Python puro proxy_tools é construído a partir da versão fixada. As saídas ficam em `dist`. Para regenerar os stubs, use `grpcio-tools==1.71.0` e `python -m grpc_tools.protoc -I studio --python_out=studio --grpc_python_out=studio studio/forja.proto`.

Para execução do fonte, instale as dependências da plataforma com `py -3.12 -m pip install -r build/requirements-win.txt` e abra `desktop.py` com pythonw. Blender 4.3.2 foi a versão exercitada nos testes. O fonte mantém os arquivos da v0.4, inclusive seu iniciador de console, para compatibilidade. O executável da v0.5 usa `bootstrap.py`.

- `verificar.py` testa a base v0.4. Suas simulações de motor são restritas aos testes.
- `tests/runtime.py` verifica RPC, autenticação, estado, pausa e recuperação. Falta de RAM e indisponibilidade do motor são injetadas em teste.
- `tests/acceptance.py` reconstrói e edita o Svartalfheim com dados fornecidos, Blender e gRPC reais. Gera as malhas, relatório e comparação em `evidencias`.
- `tests/loop.py` injeta exclusivamente a proposta do crítico para tornar a decisão repetível. A geometria, os renders, as métricas e o rollback são reais.
- `tests/viewport_bench.py` usa Playwright e Chromium com WebGL em software para medir a rotação e provocar perda/restauração de contexto. O adaptador de teste encaminha as chamadas JS ao cliente gRPC real. Defina `FORJA_TEST_CHROMIUM` para indicar o binário do Chromium quando necessário.

## Limitações verificadas

O ensaio do Svartalfheim mede geometria visível a partir de máscaras ortográficas aproximadas. A interseção volumétrica perde concavidades, lâminas finas e detalhes internos. A projeção de cor em vértices inclui iluminação da imagem original. A lança do ensaio é um adereço paramétrico aproximado. Separar faces pode abrir costuras. Escala e translação operam em eixos locais; um pivô de escala não é uma articulação. A calibração da referência usa recorte, escala e deslocamento manuais. Não há inferência anatômica confiável, teste geral de colisão/interseção, baking UV multivista, rigging ou retopologia automática nesta entrega. Substituição por asset arbitrário, remesh/regeneração generativa isolada e Hunyuan3D-2mv não estão habilitados. A edição direta de material cria um material PBR uniforme na peça selecionada.

O build Windows foi gerado em Linux. O ensaio de viewport foi feito em Chromium com software rasterizer. A instalação, a janela WebView2, a inferência em uma GTX 1050 e as respostas reais de uma instalação Ollama/Zero123/Modelado permanecem para validação em hardware compatível. As medições detalhadas e limitações ficam em `evidencias`.
