# Experimento dos andares (descartável)

Código usado em 15/12/2026 para as imagens e medições do [docs/14](../../docs/14-mapas-andares-e-visao.md#8-medições-do-experimento). Serve de ponto de partida para a tarefa F0-03 e **não** de modelo de código: está compacto, sem testes e desenha só pela CPU. A F0-03 acrescenta o caminho pela placa de vídeo e apaga esta pasta ao terminar.

Dentro desta pasta, depois da F0-01:

```bash
uv run python shots.py   # grava a.png, b.png e c.png
uv run python bench.py   # tempo por quadro e por cálculo de visão
uv run python assets_bench.py   # assets soltos, fundidos, pincel e animados
```

`spike.py` usa o modo sem janela. Para medir com janela de verdade, remova a linha com `SDL_VIDEODRIVER`.
