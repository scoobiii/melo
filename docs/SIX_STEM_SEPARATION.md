# MELO — Separação em seis fontes

O wrapper `packages/separation/instruments.py` usa o modelo
`htdemucs_6s` para estimar seis stems:

| Stem | Conteúdo esperado |
|---|---|
| vocals | voz principal e elementos vocais que o modelo consiga reconhecer |
| drums | bateria e percussão agrupadas |
| bass | baixo |
| guitar | guitarras |
| piano | piano e fontes próximas aprendidas pelo modelo |
| other | demais fontes não classificadas nas cinco categorias anteriores |

Essas categorias são classes de separação do modelo, não uma promessa de
isolamento de cada instrumento físico. Por exemplo, bumbo, caixa, pratos e
tons continuam agrupados em `drums`; sintetizadores, metais e cordas podem
aparecer em `other`. Vazamento e artefatos são possíveis.

## Execução

```bash
PYTHONPATH=. python scripts/separate_instruments.py faixa.wav \
  --out output/stems --device cpu --segment 10 --shifts 1
```

O arquivo de entrada deve ser local e o usuário deve ter autorização para
processá-lo. O MELO não baixa áudio de serviços de streaming.

O wrapper valida todas as seis saídas antes de publicá-las e recusa
sobrescrever arquivos existentes. O teste unitário mocka Demucs; qualidade
perceptual, SDR e vazamento precisam ser avaliados com faixas reais.

## Limite de memória e Android

Comece com `--device cpu --segment 10 --shifts 1`. A inferência em CPU ARM64
pode ser lenta e o modelo pode exceder a memória disponível em celulares.
Não há garantia de execução no Android/Termux nem de caber no teto de RAM do
dispositivo. Medir RSS, tempo, temperatura e estabilidade com uma faixa curta
antes de processar arquivos longos.

## Análise de arranjo

A separação em stems é uma etapa distinta da classificação de estrutura
musical. Intro, verso, refrão, ponte, solo e outro não são inferidos por
este comando. Essa etapa exige análise temporal de energia, timbre, ritmo,
repetição e, idealmente, revisão auditiva; não se deve rotular seções sem
evidência suficiente.
