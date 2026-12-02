# Estilo dos sumários (por defeito)

Usado quando a pasta da cadeira não tem `sumarios/estilo.md`. Se o professor
tiver o seu próprio ficheiro de estilo, esse manda.

Regras:
- Resumo: título curto, até 100 caracteres. Por exemplo "Tema - parte N" ou
  "Tema - exercícios".
- Sumário: 2 a 6 linhas, uma por tópico, frases nominais curtas, sem ponto final.
  Cada linha vira um parágrafo no netPA.
- Aulas práticas e laboratoriais: o que os alunos fizeram (exercícios, montagem,
  simulação, ficha de avaliação), ligado ao tema da teórica dessa semana.
- Português europeu, com acentos corretos (o netPA aceita UTF-8).
- Sem negrito, markdown nem HTML: o script converte cada linha num parágrafo.

Exemplo genérico:

| Turmas | Resumo | Sumário |
|---|---|---|
| T* (teórica) | Tema A - parte 1 | Apresentação da unidade curricular / Conceito X e porque importa / Primeiros exemplos de X |
| L* (laboratório) | Tema A - exercícios | Exercícios sobre X / Resolução em grupo e correção no quadro |

(`/` separa linhas.)

## Ficheiro de estilo do professor

Cada professor pode criar `sumarios/estilo.md` na pasta da cadeira (ver
`assets/estilo.exemplo.md` nesta skill) com:
- exemplos de sumários que já lançou, para manter o tom e a numeração;
- notas sobre as suas turmas (horários, turmas com particularidades no netPA,
  número habitual de presenças).
