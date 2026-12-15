# Arquitetura

A aplicação usa PyWebView / WebView2 e Three.js. A bridge Python chama um serviço gRPC no loopback com token de sessão. O serviço mantém projetos, referências, revisões e configurações no SQLite. Operações pesadas são serializadas em um worker e os motores são subprocessos em ambientes separados.

O adaptador Hunyuan Mini carrega condicionador, DiT e VAE sob demanda, em CPU FP32, e ajusta o número de consultas volumétricas por bloco na extração. O serviço verifica RAM e memória comprometível no Windows. A rota MV ainda carrega o pipeline upstream sem o mesmo wrapper por componentes. O cancelamento encerra o subprocesso; não há checkpoint de latentes. O GLB original é preservado como uma revisão validada estruturalmente.

Os recursos opcionais de produção usam os scripts externos em `backend/`. O build precisa incluí-los como dados para que Blender e o motor de referência consigam executá-los. A instalação limpa e o empacotamento Windows 0.8 ainda precisam de teste integral.
