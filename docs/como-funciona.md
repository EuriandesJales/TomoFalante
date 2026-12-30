# Como o TomoFalante funciona

Guia para entender o código. Leia com ele aberto ao lado: cada parte diz qual arquivo olhar. Os motivos das escolhas estão no [desenho](superpowers/specs/2026-12-30-tomofalante-etapa1-design.md).

## A ideia

Entre o PDF e o áudio existe um **roteiro**: um arquivo de texto por capítulo, com o que será falado. É ele que permite corrigir à mão, continuar de onde parou e preencher uma figura meses depois, sem reler o livro.

```mermaid
flowchart LR
  A[PDF] --> B{A página tem texto?}
  B -->|sim| D[Limpeza]
  B -->|é foto ou está quebrado| C[OCR] --> D
  D --> E[Capítulos]
  E -->|você confirma a lista| F[Roteiro]
  F -->|você edita, se quiser| G[Voz]
  G --> H[MP3 e playlist]
  F -.-> I[Lacunas]
  I -->|você descreve| F
```

## O mapa dos arquivos

Todos em `src/tomofalante/`, na ordem em que entram em cena.

| Arquivo | O que faz |
| --- | --- |
| `cli.py` | O comando: opções, perguntas e mensagens. É a única parte que conversa com a pessoa |
| `livro.py` | A sequência completa, a pasta do livro e o que a ferramenta lembra |
| `dependencias.py` | Confere os programas externos e diz como instalar |
| `modelo.py` | Os tipos usados por todos: `Pagina`, `Linha`, `Caixa`, `Desenho` |
| `pdf.py` | Lê o PDF: letras com posição e tamanho, desenhos e sumário |
| `exame.py` | Decide o que fazer com cada página: ler, mandar para o OCR ou pular |
| `ocr.py` | Fala com o Tesseract e recusa leitura ruim |
| `capitulos.py` | Acha os capítulos e guarda a lista editável |
| `limpeza.py` | Margens, colunas, notas de rodapé e parágrafos |
| `lacunas.py` | Separa do texto o que a voz não lê: código, equação, tabela e figura |
| `roteiro.py` | Monta o texto de cada capítulo e o que a voz recebe |
| `voz.py` | Liga o Piper ao ffmpeg e grava o MP3 |
| `descrever.py` | Percorre as lacunas abertas e guarda as respostas |

## O caminho de um livro

A função `processar`, em `livro.py`, é o melhor lugar para começar a ler.

1. **Ler.** `pdf.py` devolve cada linha com a posição na página. Sem a posição, não haveria como separar um cabeçalho de um parágrafo.
2. **Examinar.** `exame.py` classifica a página. Foto da página inteira ou texto que não forma palavras vai para o OCR. O que já foi reconhecido fica guardado e não é lido de novo.
3. **Recusar, se for o caso.** Se mais de 10% das páginas do livro saírem ruins do OCR, a ferramenta para: um áudio cheio de erros é pior que nenhum.
4. **Achar os capítulos.** Primeiro pelo sumário do PDF, depois pelos títulos no texto. A lista aparece para você confirmar.
5. **Escrever o roteiro.** O texto limpo entra em parágrafos. O que não dá para ler vira uma linha `[FALTA ...]`.
6. **Gerar a voz.** O texto passa do Piper para o ffmpeg. O MP3 só recebe o nome final quando está completo.

## Como ele sabe o que refazer

Cada áudio guarda uma **marca**: um resumo (SHA-256) do texto falado, da voz, do ritmo, do nome do livro e do número de capítulos. Na próxima vez, a ferramenta calcula a marca de novo. Igual, o áudio fica; diferente, só aquele capítulo é refeito. É por isso que não existe um comando "continuar".

O mesmo truque mostra se você editou um roteiro. Editado, ele nunca é trocado sem perguntar, e uma cópia `.txt.antigo` fica guardada.

## O que fica guardado

| Onde | O que |
| --- | --- |
| `<livro>/roteiro/capitulos.txt` | A lista de capítulos, editável |
| `<livro>/roteiro/NN - título.txt` | O que será falado |
| `<livro>/roteiro/lacunas.json` | O tipo, a página e o lugar de cada lacuna, e a sua descrição. Não apague |
| `<livro>/roteiro/.estado.json` | As marcas, a voz e o ritmo |
| `<livro>/roteiro/.ocr/` | O texto reconhecido, só em livro escaneado |
| `~/.config/tomofalante/pastas.json` | A última pasta escolhida e a de cada livro, pela marca do arquivo, sem o nome |

Para recomeçar um livro do zero, apague a pasta dele. As suas edições e descrições vão junto.

## Lacunas

Uma lacuna aberta faz a voz dar um aviso curto, como "Bloco de código." Ela se resolve de três jeitos: descrever com `--descrever`, trocar a linha `[FALTA ...]` por um texto no roteiro, ou responder `n`, que mantém o aviso e não pergunta mais.

Quem descreve é uma peça trocável, a classe `Pessoa` em `cli.py`. Na segunda etapa, uma IA entraria pelo mesmo lugar.

## Mexer sem medo

```bash
uv run pytest                          # tudo, em segundos
uv run pytest tests/test_lacunas.py    # uma parte só
```

Cada arquivo do código tem um teste com o nome dele, menos `modelo.py`, que só tem tipos. `tests/fabrica.py` cria os PDFs, e `tests/conftest.py` troca a voz por uma de mentira. `test_revisao.py` guarda um teste para cada defeito achado na revisão, e `test_destino.py`, os da escolha da pasta.

Os números que decidem o que é figura, tabela ou página ruim são constantes no alto de cada arquivo. Mudar um deles pode melhorar um livro e piorar outro: confira com mais de um.
