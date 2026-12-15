# Memória, execução e limites do FORJA 0.8

A implementação atual não é um paginador de modelos em disco. Ela usa carregamento sob demanda de componentes no Hunyuan Mini e permite que o sistema operacional gerencie sua própria memória virtual. A paginação configurada pelo autor foi manual (C: 2.560 MB; D: 16.384 MB). A consulta de capacidade não mede o uso de paginação durante a inferência.

## Rota atual

- `backend/hunyuan_run.py`: LazyPart, StagedPipeline, Safetensors, CPU FP32, seed 12345, três threads de cálculo e uma de interop. A escolha de lote é feita uma vez antes da extração (256, 512, 2048). O pipeline MV não utiliza o wrapper de residência por componentes.
- `backend/service.py`: um worker para operações pesadas, subprocessos, cancelamento, memória física via psutil e memória comprometível via GlobalMemoryStatusEx. Em Windows, a reserva Hunyuan é 1,5 GiB física e 3 GiB comprometível; início da tarefa exige 3 GiB físicos livres. Outros motores são monitorados com reserva de 2,5 GiB.
- `desktop/app.js`: telemetria de CPU, RAM e disco aproximadamente a cada 1,2 s, renderização sob demanda.
- `backend/engines.py`: ambientes isolados, caches locais, perfil de parâmetros por motor.

## Próxima etapa de engenharia

Um scheduler de recursos deverá medir cada etapa (carga, segmentação, difusão, decodificação, extração, exportação), estabelecer orçamento de memória e CPU, e definir fronteiras seguras para descarregar e retomar. O cache em disco deverá possuir quota, manifestos, verificação de integridade e recuperação de falhas. Não modificar pagefile automaticamente sem consentimento; não prometer que armazenamento substitua VRAM.

Os testes deverão manter referência, pesos, seed e perfil fixos, medir tempo, pico de RAM, commit, I/O e responsividade, e comparar silhueta, superfície, normais, topologia e detalhes. Redução de resolução ou quantização deverá ser explícita. Nenhuma aceleração numérica é reivindicada sem benchmark.
