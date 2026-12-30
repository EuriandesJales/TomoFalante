# TomoFalante, etapa 1: do PDF ao áudio

Data: 2026-12-30. Situação: aprovado e construído em 2026-12-30. Os resultados estão em `docs/conferencia-etapa1.md`.
Plano: `docs/superpowers/plans/2026-12-30-tomofalante-etapa1.md`.

Itens marcados com **(proposta)** foram escolhidos por quem escreveu o documento e apresentados ao Euriandes, que não pediu mudança. Continuam fáceis de trocar.

## Para que serve

Muitos livros não têm audiobook porque o autor não produz nem autoriza um. Quem comprou o livro, em geral em PDF, fica sem opção de ouvir. O TomoFalante deixa essa pessoa gerar o próprio áudio, no próprio computador, para uso pessoal.

## Etapas

1. **Esta:** texto do PDF, incluindo livro escaneado, vira um áudio por capítulo. Imagens, equações e fluxogramas não são descritos ainda: a voz avisa o que havia ali, e o lugar fica marcado.
2. **Depois, com documento próprio:** uma IA na internet descreve o que foi pulado, dentro da cota grátis. Gemini primeiro, OpenRouter de reserva **(proposta)**. Uma fila guarda o que falta para continuar em outro dia.

## Decisões

| Decisão | Quem | Por quê |
|---|---|---|
| Começar só com texto; IA para imagens fica na etapa 2 | Euriandes | Ter algo útil antes de depender de cota |
| Um áudio por capítulo, na mesma pasta | Euriandes | Mais resistente a falhas, e a pasta vira playlist |
| Roteiro em texto entre o PDF e o áudio | Euriandes | Corrigir à mão, continuar de onde parou e preencher depois |
| Reconhecer livro escaneado, usar OCR e recusar leitura ruim | Euriandes | Há livros em que cada página é uma foto |
| Tesseract, e não PaddleOCR | Euriandes | Cerca de 2% a menos de acerto em troca de metade do tempo |
| A voz avisa "bloco de código" e "expressão matemática" | Euriandes | O ouvinte sabe que havia algo ali |
| Descrever lacunas à mão | Euriandes | Funciona sem IA, continua sem cota e valida a fila sem gastar cota |
| IA grátis, com fila e checkpoint | Euriandes | Custo zero, mesmo que leve vários dias |
| Usar a voz e o áudio que já estão no computador | Euriandes | Piper e a voz Faber já funcionam no `ler` |
| `pypdfium2` para ler o PDF | Proposta aceita | Mais rápido nos testes, completo e com licença livre |
| Gemini primeiro, OpenRouter de reserva | Proposta | Confirmar as cotas no começo da etapa 2 |

As demais propostas estão marcadas ao longo do texto.

## Objetivos

- Um comando transforma um PDF numa pasta de áudios numerados, um por capítulo.
- O botão de avançar do player vai para o próximo capítulo.
- Livro que é só imagem é reconhecido e passa por OCR. Se a leitura sair ruim, a ferramenta se recusa a continuar.
- Interromper não perde trabalho: rodar de novo continua de onde parou.
- Quem quiser pode descrever à mão as imagens e as outras lacunas, sem IA.
- O roteiro já nasce pronto para a etapa 2 preencher as lacunas.
- Nada do livro sai do computador nesta etapa.

## Fora desta etapa

- Descrever imagens, equações, tabelas e fluxogramas com IA.
- EPUB e outros formatos.
- Tela gráfica ou celular: é um comando de terminal **(proposta)**.
- Livros em outros idiomas: a voz instalada é em português. Se o texto não parecer português, a ferramenta avisa e pergunta se continua **(proposta)**.

## O que seria fracasso

- Áudio com lixo no meio: cabeçalho repetido, número de página, equação quebrada ou texto mal reconhecido.
- Pular conteúdo sem deixar registro.
- Quebrar a trava (DRM) ou a senha de um livro. PDF que pede senha para abrir é recusado com uma mensagem clara.
- Ajudar a distribuir os áudios. Não há envio nem compartilhamento.
- Livros, roteiros ou áudios irem parar no repositório.

## Caminhos considerados

**Estrutura**

| Caminho | Troca |
|---|---|
| Direto, do PDF para o áudio | Mais simples, mas a etapa 2 refaria quase tudo |
| **Com um roteiro no meio (escolhido pelo Euriandes)** | Um passo a mais; em troca, permite corrigir à mão, continuar de onde parou e preencher as lacunas depois |
| IA local que analisa a página | Separa melhor equações e colunas, mas é pesada para a placa de 3 GB |

**OCR**, medido em páginas nítidas do LPI Linux Pro, no i5-9300HF:

| Opção | Por página | Letras certas (2 páginas) |
|---|---|---|
| **Tesseract 5.5.6 do openSUSE (escolhido e instalado)** | 0,62 s; 0,19 s com 4 processos | 97,5% (1 página) |
| Tesseract 5.5.4 com o modelo `tessdata_best` | 2,7 s | 98,3% e 99,2% |
| PaddleOCR v6 pequeno, via ONNX | 5,3 s | 100% |
| PaddleOCR v5, instalação oficial | 4,5 s | 99,7% e 100% |

A escolha foi feita com os números do `tessdata_best`. O modelo do pacote do openSUSE é bem mais rápido e errou um pouco mais na mesma página (97,5% contra 98,3%). Os erros são principalmente em comandos em itálico: `ls -l` virou `& -/`. Na construção, com a página ampliada e 4 processos em 16 páginas, os dois modelos empataram: 98,1% e 98,9% no instalado, 98,1% e 98,8% no `tessdata_best`, com 0,27 s contra 0,75 s por página. Fica o instalado.

**Leitura do PDF**, medida em 40 páginas do livro de Criptografia:

| Opção | 578 páginas (projeção) | Por que sim ou não |
|---|---|---|
| **pypdfium2 (escolhido)** | 14 s | Lê, desenha a página para o OCR e tem licença BSD/Apache; exige mais código para montar linhas e parágrafos |
| PyMuPDF | 25 s | Já entrega blocos de texto, mas a licença é AGPL ou paga |
| pypdf | 42 s | Não desenha a página |
| pdfplumber | 155 s | Lento, e pareceu colar palavras |

O tamanho real da letra no pypdfium2 é o tamanho da fonte multiplicado pela escala da matriz do caractere. Só o tamanho da fonte não basta.

O OCR fica atrás de uma interface pequena, para que trocar de motor não mexa no resto **(proposta)**.

## Como funciona para quem usa

```
$ tomofalante "Pentest em redes sem fio.pdf"

347 páginas, com texto. 24 capítulos encontrados no sumário:

   1  capítulo 1      pág. 15
   2  capítulo 2      pág. 20
   ...
  24  apêndice E      pág. 340

Pasta: /home/voce/Músicas/TomoFalante/Pentest em redes sem fio

[Enter] gerar   [e] editar a lista   [p] trocar a pasta   [q] sair
```

A pasta criada é **(proposta)**:

```
~/Músicas/TomoFalante/Pentest em redes sem fio/
  01 - capítulo 1.mp3
  02 - capítulo 2.mp3
  ...
  Pentest em redes sem fio.m3u8   playlist
  roteiro/
    capitulos.txt                   a lista, editável
    01 - capítulo 1.txt             o que será falado
    lacunas.json                    o que foi pulado e onde está
```

A pessoa escolhe a pasta com `[p]` na tela ou com `--saida` (pedido do Euriandes, depois da primeira entrega). A ordem é: `--saida`, a pasta em que o livro já está, a última escolha, `~/Músicas/TomoFalante`. Trocar com `[p]` leva o que o livro já tem; se o destino já tiver uma pasta com esse nome, nada muda. Usar `--saida` num livro que já existe em outro lugar começa um novo ali e não mexe no antigo. A lembrança fica em `~/.config/tomofalante/pastas.json`, sem o nome dos livros.

Rodar o mesmo comando de novo só gera o que falta ou mudou. Quem corrige um roteiro à mão e roda de novo refaz apenas o áudio daquele capítulo. A ferramenta nunca sobrescreve um roteiro editado: se a lista de capítulos mudar e isso exigir reescrevê-lo, ela pergunta antes e guarda uma cópia **(proposta)**. Edição de capítulo que não mudou continua valendo, mesmo que o número dele mude.

## Partes

### 1. Examinar o PDF

Cada página recebe um tipo:

- **Com texto:** o texto do PDF é aproveitável.
- **Escaneada:** quase nenhum texto e uma imagem desenhada cobrindo a página. Vai para o OCR.
- **Texto quebrado:** há texto, mas ele não forma palavras em português. Também vai para o OCR **(proposta)**.
- **Vazia ou só ilustração:** sem texto para ler. Uma ilustração vira lacuna.

Um livro pode misturar os tipos: só as páginas que precisam passam pelo OCR.

Cuidado encontrado no LPI Linux Pro: cada página declara as 267 imagens do livro, mas desenha uma só. É preciso olhar o que a página desenha, não o que ela declara.

### 2. Reconhecer texto (OCR)

- Tesseract em português, no computador. O texto reconhecido fica guardado para aquele PDF, então o OCR não se repete nem se mistura com o de outra cópia.
- O Tesseract informa uma confiança por palavra. As páginas boas testadas ficaram entre 86 e 95.
- Página com média abaixo de 70 é considerada ruim **(proposta)**. O valor foi conferido com páginas borradas de propósito.
- Se a página ruim tem cinco ou mais linhas quase perfeitas, o problema é uma figura: o texto bom é aproveitado e o resto vira lacuna.
- O Tesseract pode pular quase uma página inteira sem avisar. A ferramenta mede quanta tinta ficou fora do que foi lido; acima de 70%, o lugar vira uma lacuna "figura".
- Se mais de 10% das páginas reconhecidas forem ruins, a ferramenta para, lista essas páginas e não gera áudio. Até 10%, cada página ruim vira lacuna e aparece no resumo final **(proposta)**.
- Se o Tesseract ou o português dele não estiver instalado, a ferramenta mostra o comando de instalação. Ela não instala nada sozinha.

### 3. Achar os capítulos

Nesta ordem, até uma funcionar:

1. O sumário embutido no PDF. O nível usado é aquele em que os títulos parecem capítulos. No livro de Criptografia, as "PARTES" estão acima dos capítulos. O nome da parte é falado no começo do primeiro capítulo dela, que também leva o texto de abertura da parte **(proposta)**.
2. Títulos no texto, como "Capítulo 3". Só quando há menos de três deles valem também as linhas em letra bem maior.
3. A pessoa escreve a lista à mão.

A lista sempre aparece para confirmação. A opção de editar abre `capitulos.txt`, uma linha por capítulo com página inicial e título. Capa, sumário, créditos, referências e índice remissivo vêm desmarcados, e dá para marcar **(proposta)**.

### 4. Escrever o roteiro

O texto de cada capítulo, limpo para ser ouvido:

- Saem cabeçalho, rodapé e número de página.
- Palavras cortadas no fim da linha são reunidas ("preva-lece" vira "prevalece"), e as linhas voltam a formar parágrafos.
- Página em duas colunas é lida uma coluna por vez.
- Notas de rodapé vão para o fim do capítulo, para não cortar a frase **(proposta)**.
- Legendas de figuras e tabelas são lidas, porque são texto **(proposta)**.
- Endereços de internet são lidos como "link", como o `ler` já faz **(proposta)**.

Figura, equação em linha própria, tabela e bloco de código viram lacunas, numa linha só:

```
O teorema de Euler afirma que, para cada a e n
que sejam relativamente primos:
[FALTA equação 8.4, página 206]
```

A voz avisa o que havia ali, para o trecho não parecer um salto (pedido do Euriandes):

| Lacuna | O que a voz diz |
|---|---|
| Bloco de código | "Bloco de código." |
| Equação | "Expressão matemática." Com número no livro: "Expressão matemática 8.4." **(proposta)** |
| Figura ou fluxograma com legenda | Só a legenda, que já começa com "Figura 5.23" **(proposta)** |
| Tabela com legenda | Só a legenda, que já começa com "Tabela 8.2" **(proposta)** |
| Figura ou tabela sem legenda | "Imagem." ou "Tabela." **(proposta)** |
| Página que o OCR não conseguiu ler | "Página 37, ilegível." **(proposta)** |

Várias equações seguidas geram um aviso só, "Expressões matemáticas.", mas cada uma continua marcada no roteiro **(proposta)**. Imagens decorativas, como logotipos e enfeites que se repetem, não são anunciadas nem viram lacuna **(proposta)**. Nesta etapa a ferramenta não distingue fluxograma de figura.

O `lacunas.json` guarda, para cada uma, um identificador, o tipo, a página e o retângulo que ela ocupa, para a etapa 2 recortar a imagem. As lacunas ainda abertas são o checkpoint. Se a pessoa trocar a linha `[FALTA ...]` por um texto, a lacuna conta como resolvida.

Limites conhecidos:

- Símbolos no meio da frase podem sair errados: no livro de Criptografia, "φ(n)" é extraído como "f(n)".
- Em página escaneada, separar código, tabela e equação do texto é menos confiável.
- Os outros limites, vistos na conferência, estão em `docs/conferencia-etapa1.md`.

### 5. Gerar o áudio

- Piper com a voz `pt_BR-faber-medium`, já instalados pelo KitMagoLinux. O comando é `piper-tts`. A voz e a velocidade podem ser trocadas por opção.
- MP3 mono de 64 kbps, feito com `ffmpeg`. Um livro de 23 h ocupa uns 660 MB **(proposta)**.
- Cada arquivo leva o nome do livro como álbum, o título do capítulo e o número da faixa, para o player manter a ordem.
- O arquivo só recebe o nome final quando está completo. Um capítulo interrompido nunca parece pronto.
- A ferramenta guarda uma marca do roteiro, da voz e da velocidade usados em cada áudio. Se algo mudar, só aquele capítulo é refeito.
- Um capítulo que falha não impede os outros. O resumo final diz qual falhou.

### 6. Descrever à mão (ideia do Euriandes)

`tomofalante --descrever livro.pdf` percorre as lacunas abertas, mostra o recorte da página e pergunta que texto vai representá-lo:

```
Lacuna 3 de 152, capítulo 5, página 100
Figura 5.23 – AP envia uma mensagem de OK para o STA.
(imagem aparece aqui)

Descrição, ou [Enter] pular  [n] não descrever  [e] editor  [q] sair
>
```

Serve para três coisas: usar a ferramenta sem IA, continuar quando a cota acabar, e validar a fila, os recortes e o checkpoint sem gastar cota. Não valida a qualidade das descrições da IA.

- Cada resposta é gravada na hora. Sair e voltar outro dia continua da próxima lacuna aberta.
- "Pular" deixa a lacuna aberta, para depois ou para a IA. "Não descrever" mantém o aviso curto da voz e não pergunta de novo, nem gasta cota na etapa 2 **(proposta)**.
- Vale para figura, equação, tabela, código e página ilegível **(proposta)**.
- No terminal kitty, a imagem aparece ali mesmo. Nos outros, abre no visualizador do sistema **(proposta)**.
- No fim, a ferramenta oferece refazer o áudio só dos capítulos que mudaram **(proposta)**.
- A descrição guarda quem a escreveu, pessoa ou IA. A IA nunca troca o texto de uma pessoa, e a descrição não se perde se o roteiro for refeito **(proposta)**.

A pessoa é o primeiro "descritor". Na etapa 2, o Gemini e o OpenRouter entram pela mesma interface.

### 7. Resumo final

Mostra os capítulos gerados, a duração total, quantas lacunas ficaram por tipo, as páginas ruins e a pasta.

## Tempo esperado

- Voz: 76 s de áudio em 5 s, cerca de 14 vezes mais rápido que a fala. O livro de Criptografia, com 578 páginas e umas 23 h de áudio, levaria perto de 2 h.
- OCR: 2 min 45 s para as 267 páginas do LPI Linux Pro, medidos com 4 processos e o computador em uso. Com 8 processos não melhorou.

O tempo da voz é uma projeção a partir de um capítulo por livro.

## Métricas

As metas são **(proposta)**. "Hoje" é o que já foi medido em amostras, antes da construção.

| O que medir | Hoje | Meta da etapa 1 | Como medir |
|---|---|---|---|
| Velocidade da voz | 14x a fala | 10x ou mais | Duração do áudio ÷ tempo, em um capítulo por livro |
| Velocidade do OCR | 0,19 s por página | Até 1 s por página | LPI Linux Pro inteiro |
| Letras certas no OCR, página nítida | 97,5% | 97% ou mais | 3 páginas transcritas à mão |
| Capítulos certos, livro com sumário | Não medido | 100% | Pentest e Criptografia, contra o sumário impresso |
| Figuras e tabelas com legenda reconhecidas | Não medido | 90% ou mais | Contra as legendas de 20 páginas por livro |
| Frases perdidas sem registro | Não medido | 0 | 3 páginas por livro, comparadas com a imagem |
| Cabeçalho, rodapé ou número lido por engano | Não medido | 0 | As mesmas páginas |
| Trabalho refeito depois de interromper | Não medido | Só o capítulo interrompido | Ctrl+C no meio de um capítulo |
| Tamanho do áudio | Cerca de 29 MB por hora (cálculo) | Até 30 MB por hora | Arquivos gerados |
| Acessos à internet | Não medido | 0 | Gerar um capítulo com a rede desligada |

Os resultados estão em `docs/conferencia-etapa1.md`. Uma meta não atingida é registrada com o número real, e o Euriandes decide se corrige ou aceita.

Para a etapa 2, as metas iniciais são custo zero, nenhuma lacuna enviada duas vezes e nenhum texto de pessoa trocado pela IA. Referência de volume: o Criptografia tem cerca de 270 figuras e tabelas com legenda, e o Pentest, cerca de 165, fora as equações.

## Como saber que ficou pronto

Testes automáticos usam PDFs pequenos criados pelos próprios testes, nunca trechos dos livros. Além disso, uma conferência manual com quatro livros do Euriandes:

| Livro | O que prova |
|---|---|
| Pentest em redes sem fio | Caso comum: sumário simples e muitas figuras |
| Criptografia e Segurança de Redes | Capítulos dentro de partes, equações e tabelas |
| Guia da LGPD | PDF sem sumário |
| LPI Linux Pro | Livro escaneado e sem sumário |

Em cada um: os capítulos batem com o livro, um trecho ouvido do começo, do meio e do fim não tem lixo, e o botão de avançar troca de capítulo. Também se testa interromper no meio e continuar, editar um roteiro e ver só aquele capítulo mudar, e recusar um PDF com senha e um escaneamento ruim.

## Decidido no como

- Python, como o `ler`, instalado com `uv` **(proposta)**.
- Reaproveitar do `ler` (MantoLinux) as ideias de limpeza de texto, copiando o necessário em vez de depender dele **(proposta)**.
- Tudo local e sem internet depois de instalado.
- `.gitignore` bloqueia PDF, áudio e roteiro.

## Dependências

O `README.md` traz esta lista e como instalar cada item, com ou sem o KitMagoLinux. Ao começar, a ferramenta confere todas e, se faltar alguma, diz qual é e como instalar.

| Programa | Para quê | Neste computador | De onde vem |
|---|---|---|---|
| Python 3.13 | Rodar a ferramenta | Instalado (3.13.18) | openSUSE |
| `uv` | Instalar a ferramenta e as bibliotecas dela | Instalado (0.13.10) | KitMagoLinux |
| Piper (`piper-tts`) | Gerar a voz | Instalado (1.9.3) | KitMagoLinux, seção programacao |
| Voz `pt_BR-faber-medium` | Voz em português | Instalada, em `~/.local/share/piper` | KitMagoLinux, seção programacao |
| `ffmpeg`, com suporte a MP3 | Criar os MP3 com nome e número de faixa | Instalado (8.1.3) | openSUSE |
| Tesseract 5 | Ler livro escaneado | Instalado (5.5.6) | openSUSE, pacote `tesseract-ocr` |
| Português do Tesseract | Reconhecer acentos e palavras | Instalado | openSUSE, pacote `tesseract-ocr-traineddata-por` |
| `pypdfium2` 5 | Tirar texto e imagem das páginas | Vem com a ferramenta | PyPI, instalada pelo `uv` |

Para instalar o Tesseract em outro computador:

```
sudo zypper install tesseract-ocr tesseract-ocr-traineddata-por
```

O Tesseract só é exigido quando o livro tem páginas que precisam de OCR **(proposta)**. As versões das bibliotecas Python ficam fixadas no projeto.

## Fica com quem constrói

- Os critérios exatos para reconhecer cabeçalho, coluna, equação, tabela e código.
- Os limites de "quase nenhum texto" e "não parece português".
- A organização interna do código e os nomes das opções.
