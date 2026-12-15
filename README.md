# FORJA 3D · Svartalfheim — reconstrução primeiro (0.6 dev)

Pacote de código-fonte para Windows x64. **Não é um instalador já compilado nem uma reconstrução validada.** Não contém pesos, dependências dos motores ou executável pronto. O ZIP v0.4 fornecido foi inspecionado: seu motor usa o CLI do Modelado/TripoSR. Esta versão independente preserva os arquivos de referência visual em `reference/`, mas não reproduz integralmente o frontend anterior.

## Início

1. Extraia para `D:\Forja\src` (não apague projetos nem modelos existentes). Instale Python 3.11 x64, Git for Windows, Node.js LTS e WebView2 Runtime se estiverem ausentes.
2. Execute `INSTALAR.cmd` para instalar a bancada e compilar `D:\Forja\dist\Forja3D\Forja3D.exe`.
3. Execute `MOTORES.cmd`. Escolha um motor; leia os termos do código e dos pesos. SF3D/SPAR3D podem exigir conta e aceite gratuitos no Hugging Face. Dependências C++ (Visual Studio Build Tools) podem ser necessárias. Logs em `D:\Forja\engines\<motor>\install.log`.
4. Abra `ABRIR.cmd`, crie um projeto, carregue a vista frontal e, se usar Hunyuan MV, adicione pelo menos uma vista independente. Selecione o motor. Na primeira execução permita download de pesos auxiliares; após validar, desmarque para tentar offline. Clique em Reconstruir imagem. A inferência é local, não usa créditos.
5. Exporte GLB original. Blender e Ollama não são necessários para reconstruir ou copiar GLB.

## Motores

- Stable Fast 3D: geometria e atlas UV/texturas, CPU experimental no Windows. Perfis 512/1024/2048 de textura, não de fidelidade geométrica.
- SPAR3D: reconstrução condicionada por pontos; CPU experimental. Mesmo perfis de textura. O motor não recebe vistas independentes adicionais nesta versão.
- Hunyuan3D-2mini: difusão de geometria, CPU float32 experimental, uma imagem. Sem textura. Perfis 25/50/70 passos e grades 256/320/384; blocos 2048.
- Hunyuan3D-2mv: as imagens front/back/left/right são passadas ao modelo multivista, não apenas exibidas. Mesmos perfis, sem textura. Pode exceder 20 GB de RAM.
- TripoSR original: CPU, grade 192/256/384, blocos 2048, GLB com cores por vértice. Não equivale ao Tripo AI comercial. Não é melhoria garantida frente ao Modelado.
- Modelado existente: CLI `object`, CPU, grade 192/256/384, `--light`/`--enhance` conforme perfil. Compatibilidade das opções depende da versão instalada.

## Teste de inferência independente do desktop

Em PowerShell aberto na pasta `src`, após instalar a bancada e motor:

```powershell
.\scripts\validate.ps1 -Image 'D:\referencias\frente.png' -Engine sf3d -Online
.\scripts\validate.ps1 -Image 'D:\referencias\frente.png' -Back 'D:\referencias\costas.png' -Engine hunyuan-mv -Profile equilibrado -Online
```

O script executa o motor real, verifica o cabeçalho e a existência de malha triangular em GLB e imprime caminho, tempo, vértices, triângulos, materiais e texturas. Isso não certifica fidelidade. O log e o modelo ficam em `D:\Forja\validation`. Remova `-Online` para testar caches offline. Não existe fallback de malha artificial. Os motores não estão validados no hardware alvo; instalações, pesos e inferência podem falhar.
