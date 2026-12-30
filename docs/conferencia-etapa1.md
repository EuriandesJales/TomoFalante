# Conferência da etapa 1

Feita em 2026-12-30, num i5-9300HF, com quatro livros do Euriandes: Pentest em redes sem fio, Criptografia e Segurança de Redes, Guia LGPD e LPI Linux Pro (escaneado).

## Métricas

| O que medir | Meta | Resultado | Atingiu |
|---|---|---|---|
| Velocidade da voz | 10x a fala ou mais | 14,2x, 15,7x, 16,5x e 13,9x, um capítulo por livro | sim |
| Velocidade do OCR | Até 1 s por página | 0,62 s no LPI inteiro, com desenho das páginas e o computador em uso | sim |
| Letras certas no OCR, página nítida | 97% ou mais | 98,1% e 98,9%, em duas páginas transcritas à mão (o plano pedia três) | sim |
| Capítulos certos, livro com sumário | 100% | Pentest: 24 de 24. Criptografia: capítulos 00 a 20, dentro das partes | sim |
| Figuras e tabelas com legenda reconhecidas | 90% ou mais | Todas as legendas achadas no texto dos quatro livros têm lacuna; 97% a 100% com o lugar certo no Pentest, no Criptografia e no Guia | sim |
| Frases perdidas sem registro | 0 | 0 em 12 páginas, três por livro | sim |
| Cabeçalho, rodapé ou número lido por engano | 0 | 0 nas mesmas 12 páginas | sim |
| Trabalho refeito depois de interromper | Só o capítulo interrompido | Ctrl+C no segundo capítulo: o primeiro ficou intacto, e nenhum processo sobrou | sim |
| Tamanho do áudio | Até 30 MB por hora | 27,5 MB por hora | sim |
| Acessos à internet | 0 | Capítulo gerado com a rede desligada (`unshare -rn`) | sim |

No LPI, só 6 das 9 lacunas com legenda têm o lugar certo da figura. Nas outras, a descrição à mão mostra a página inteira.

## O que mais foi testado

- **Continuar:** rodar de novo não refaz OCR, roteiro nem áudio pronto.
- **Player:** no `mpv`, o botão de avançar foi do capítulo 1 ao 2 e ao 3 pela playlist.
- **Descrever à mão:** uma figura e uma equação, sair, voltar e refazer só o capítulo que mudou.
- **Recusa:** dez páginas do LPI borradas em quatro intensidades. O borrão mais forte é recusado.
- **Ouvir:** o Euriandes ouviu um trecho de cada livro e aprovou a voz e os avisos.

- **Trocar a pasta:** num terminal de verdade, `[p]` levou um livro de um disco para outro, e a execução seguinte, sem `--saida`, achou a pasta certa.
- **Instalar do zero:** a ferramenta, o Piper 1.9.3 e a voz, com os comandos do README, em pastas temporárias. A voz baixada é idêntica à do KitMagoLinux.
- **Testes automáticos:** 225, em cerca de 11 segundos.

Tudo foi feito no openSUSE Tumbleweed. Nenhum outro sistema foi testado.

## Defeitos achados e corrigidos aqui

- Livro escaneado ganhava 51 capítulos falsos: havendo três ou mais títulos "Capítulo N", só eles contam.
- Arquivo de configuração era anunciado como expressão matemática ou lido em voz alta.
- Tabela riscada sem legenda era lida com as células misturadas.
- Numa foto borrada, o Tesseract pulava quase a página toda sem avisar. Agora isso vira lacuna.
- Rótulos ruins de uma figura condenavam o texto bom da mesma página.

## Achados da revisão final, corrigidos

Um revisor sem contato com a construção leu tudo e reproduziu 12 defeitos. Cada um ganhou um teste em `tests/test_revisao.py`. Os mais sérios:

- Descrição feita à mão sumia ao desmarcar o capítulo e marcar de novo.
- A leitura de um livro escaneado valia para outra cópia com o mesmo nome.
- Carimbo de texto da loja, como "Licenciado para Fulano", impedia o OCR.
- Letra matemática, comum em equação do Word, derrubava o livro inteiro.

Depois das correções, os roteiros dos quatro livros foram gerados de novo e comparados: ganharam duas figuras antes sem aviso e um rótulo solto.

## Limites que ficaram

- `[FALTA ...]` escrito com erro de digitação não é falado nem conta como lacuna aberta.
- Sumário com partes e capítulos chamados só de "1. Redes" vira um capítulo por parte. Dá para corrigir na lista.
- Em página escaneada, código sem `$` ou `#` na frente é lido como texto.
- Em página borrada, mas ainda legível, o Tesseract pode pular palavras sem avisar: perto de um quinto na pior página medida. O aviso só aparece quando ele pula quase a página toda.
- Matriz pequena no meio da frase é lida como letras soltas.
- O título vertical do eixo de alguns gráficos sai cortado no recorte.
- Tabela que continua na página seguinte é anunciada de novo.
- Em livro escaneado, ícones ao lado do texto viram letras soltas, inclusive no título do capítulo. Dá para corrigir na lista.
