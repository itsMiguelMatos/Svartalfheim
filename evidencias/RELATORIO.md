# Evidências da versão 0.5

## Ensaio com o material fornecido

O teste de aceitação importa a prancha original, aplica quatro máscaras de referência traçadas manualmente, aprova as vistas via gRPC, constrói a base por interseção volumétrica na CPU e usa Blender para produzir quatro renders ortográficos por revisão. O ensaio separa um trecho inferior em objeto próprio, encaixa um adereço paramétrico na superfície e bloqueia o objeto restante. A última edição aplica escala local de 1,10 em Z e material com metallic 0,65 e roughness 0,32. O teste verifica extensão geométrica, material gravado no GLB, hash de posições/índices/transformação da peça bloqueada, recusa de edição bloqueada, desfazer/refazer e identidade binária da exportação original. A escala geométrica é interna, sem calibração para metros reais.

| Arquivo | Conteúdo |
|---|---|
| 01-base.glb | Base da reconstrução por silhuetas |
| 02-separada.glb | Região separada e adereço colocado, antes da edição de escala e material |
| 03-editada.glb | Revisão exportada |
| fixture-duas-pecas.glb | Fixture mínima com duas instâncias de uma caixa para selecionar e bloquear |
| comparacao.png | Referências mascaradas, base e edição final nos mesmos quatro ângulos |
| bancada.png | Bancada Three.js carregando o resultado final em Chromium |
| svartalfheim.json | Tempos das tarefas, geometria antes/depois, parâmetros PBR, métricas por vista e hash do GLB |
| loop-teste.json | Decisão de aceitação e rollback com crítico controlado exclusivamente no teste |
| viewport.json | Benchmark em Chromium/SwiftShader e recuperação de contexto com novo desenho verificado |
| runtime-tests.txt e regressao-v04.txt | Saídas dos testes de serviço e da suíte herdada |
| build.txt e distribuicao.json | Saída do compilador NSIS, hashes e verificações de distribuição |

O benchmark de rotação usa uma superfície com 87.362 triângulos e um LOD real de 24.000 triângulos durante o movimento. A latência registrada vai do último evento de ponteiro observado ao envio de desenho WebGL pelo JavaScript. O valor de RSS pertence ao processo Python do ensaio, que hospeda o cliente e o servidor gRPC. O ensaio mede renderização por software nesta máquina; o tempo de apresentação física do monitor, consumo total do desktop Windows e a GTX 1050 não foram medidos.

## Critério do loop

O teste cria uma base independente a partir das referências, reduz propositalmente sua altura, aplica a proposta inversa e mede a IoU novamente. Em seguida tenta uma deformação adversa, que fica registrada e descartada. O arquivo de resultados identifica explicitamente o crítico usado no teste. O programa distribuído chama o Ollama local para obter as propostas.

## Cobertura e pendências

A edição geométrica, o material, os bloqueios, a navegação pelo histórico, a comparação de imagens, os renders, o GLB, o fluxo gRPC autenticado e a bancada foram exercitados. As validações de falta de RAM, Ollama offline e falha de motor têm entradas controladas. O teste de recuperação reabre o banco contendo um job interrompido. O teste de perda do contexto usa a extensão real de WebGL.

A geometria resultante ainda mostra superfícies simplificadas, falhas de volume em regiões finas e detalhes internos perdidos. A lança acrescentada é uma interpretação editável. O nível de detalhe da prancha não foi atingido. O instalador NSIS e a distribuição portátil foram montados com runtime Windows x64; instalação e execução nativa no Windows não foram exercitadas. A inferência com Modelado/DirectML, o diálogo com um modelo Ollama real e a síntese Zero123 não foram executados neste ambiente. O guia de uso registra os demais limites técnicos.
