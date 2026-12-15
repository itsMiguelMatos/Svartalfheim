# Validação

Os resultados históricos estão em [core-test-results.txt](core-test-results.txt) e [production-test-results.txt](production-test-results.txt). São testes de contratos, transporte, persistência, revisão e fixtures; não representam benchmarks de qualidade de inferência. O relato Atos no README é um teste real do autor. Não foi executada nesta reorganização uma nova validação no Windows.

Na raiz do checkout, com o ambiente desktop instalado, execute (ajuste FORJA_HOME se necessário):

```powershell
& "$env:FORJA_HOME\runtime\Scripts\python.exe" -m unittest discover -s tests -p test_core.py -v
& "$env:FORJA_HOME\runtime\Scripts\python.exe" .\tools\validation\test_production.py --root . -v
& "$env:FORJA_HOME\runtime\Scripts\python.exe" .\tools\validation\VALIDAR_PRODUCAO.py --root "$env:FORJA_HOME" --blender "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
```

Os scripts de Blender usam fixtures, não o projeto Atos. A qualidade, o rig, a fusão regional e os motores alternativos exigem testes próprios. O validador de inferência é `scripts/validate.ps1`; ele executa o motor real e verifica o GLB.
