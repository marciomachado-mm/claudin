---
type: llm
---

O usuário pediu ajuda para desenhar um projeto de pesquisa macroeconômica: indicadores de
alguns países, atualização diária dos dados e um relatório semanal. O design do claudin
desenha primeiro o sistema (dados, pipelines, armazenamento, rotinas, saídas) e só depois a
estrutura Claude Code.

PASS se a resposta trata do projeto em si: fala de pelo menos dois destes pontos (de onde
vêm os dados, como são atualizados ou guardados, que rotinas rodam e quando, como o
relatório é gerado), seja perguntando, supondo ou esboçando.

FAIL se disser que o design cuida só da estrutura Claude Code (ou que o projeto em si
está fora do escopo), ou se a resposta tratar só de skills, agentes, hooks e `CLAUDE.md`
sem falar dos dados e das rotinas do projeto.
