# MELO — Separação de fontes musicais

O wrapper `packages/separation/instruments.py` usa Demucs para estimar fontes
separadas de áudio local.

| Modelo | Stems | Limite |
|---|---|---|
| `htdemucs` (padrão) | vocals, drums, bass, other | Quatro classes; opção inicial para CPU |
| `htdemucs_6s` | vocals, drums, bass, other, guitar, piano | Mais pesado; guitarra/piano são estimativas experimentais |

`drums` não separa bumbo, caixa, pratos e tons individualmente. `other`
pode conter sintetizadores, metais, cordas e demais instrumentos. Vazamento
e artefatos são esperados; o stem de piano do modelo 6s tem qualidade limitada
segundo a documentação oficial do Demucs.

## Execução

```bash
PYTHONPATH=. python scripts/separate_instruments.py faixa.wav \
  --out output/stems --model htdemucs --device cpu --segment 7.8 --shifts 1
```

Para experimentar seis fontes, use `--model htdemucs_6s` e outro diretório
de saída. A documentação do Demucs recomenda não usar o modelo 6s sem GPU.
Os modelos Hybrid Transformer aceitam segmentos de até 7,8 segundos.

O arquivo deve ser local e o usuário deve ter autorização para processá-lo.
O MELO não baixa áudio de serviços de streaming. O wrapper recusa sobrescrever
arquivos existentes. Testes unitários mockam Demucs; qualidade perceptual,
SDR e vazamento exigem faixas reais.

## Android / CPU

Em Android ARM64 CPU-only, não presumir que o modelo caiba na RAM. Medir RSS,
tempo, temperatura e estabilidade com um trecho curto no Debian antes de
processar faixas completas. Não executar inferência pesada no Termux nativo.

## Análise de arranjo

A separação em stems é distinta da classificação de estrutura musical.
Intro, verso, refrão, ponte, solo e outro ainda não são inferidos por este
comando. Essa etapa exige análise temporal de energia, timbre, ritmo,
repetição e revisão auditiva; não rotular seções sem evidência suficiente.
