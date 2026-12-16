---
name: design
description: Desenha um projeto em duas camadas, em conversa e antes de criar qualquer arquivo. Primeiro o sistema (dados, pipelines, backend, frontend, rotinas, operação), depois a estrutura Claude Code que ajuda a construí-lo e operá-lo.
disable-model-invocation: true
argument-hint: "<projeto ou problema>"
allowed-tools:
  - Bash(python ${CLAUDE_PLUGIN_ROOT}/scripts/kb.py *)
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/kb.py *)
  - Bash(python ${CLAUDE_PLUGIN_ROOT}/scripts/sessions.py *)
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/sessions.py *)
---

Desenhe o projeto: $ARGUMENTS

O desenho tem duas camadas, nesta ordem:

1. **Projeto:** o sistema em si. Objetivo, dados, pipelines, armazenamento, backend,
   frontend, rotinas, operação e processos
2. **Claude Code:** `CLAUDE.md`, rules, skills, agentes e hooks que ajudam a construir e
   operar esse sistema. Cada peça atende a algo da camada 1

As duas são escopo deste design: não diga que ele cuida só da estrutura Claude Code. Pule
a camada 1 só quando o usuário pedir apenas o Claude Code, ou quando o projeto já existe e
o código responde por ela; nesse caso, resuma o que encontrou em poucas linhas e diga que
pulou.

Nenhum arquivo é escrito sem o usuário aceitar.

## 1. Prepare

Os comandos do claudin são pré-aprovados só na forma exata: rode cada um **sozinho**
(sem `cd`, `&&` ou `;`) e escreva o caminho com barras `/`.
Escolha o interpretador pelo sistema antes do primeiro comando: `python` no Windows, `python3` no Linux e no macOS, com o resto do comando igual. Só se o nome escolhido não existir, use o outro.

Carregue os guias da conversa e da camada 1: `brainstorm` e `grill-me` (os dois modos da
conversa) e `project-design` (o que resolver no sistema).
```bash
python ${CLAUDE_PLUGIN_ROOT}/scripts/kb.py guide brainstorm grill-me project-design
```

Se o projeto já existe no disco, mapeie antes de perguntar: manifestos da stack, código,
`CLAUDE.md`, `.claude/`, scripts de build e teste. Stack e estrutura são fatos, não
perguntas.

Se o projeto já existe, pergunte também se quer incluir o histórico de sessões dele (padrão:
não). Com o sim, rode `python ${CLAUDE_PLUGIN_ROOT}/scripts/sessions.py <caminho> --json` e
`python ${CLAUDE_PLUGIN_ROOT}/scripts/kb.py guide usage-evidence`, siga as regras de
privacidade do guia e use os agregados em "Fatos apurados": eles respondem perguntas sem
precisar fazê-las (ex.: quais skills ninguém usa, onde o trabalho trava).

## 2. Converse

A conversa tem dois modos, e você troca de um para o outro sem anunciar, nas duas camadas.

**Ideia ainda vaga** (o usuário só descreveu o projeto, ou não sabe bem o que quer): comece
no modo do guia `brainstorm`. Entenda o problema, devolva-o consolidado e abra caminhos.
Siga nele até aparecer uma direção que o usuário quer; aqui, o fim do brainstorm é passar
a fechar as decisões, sem oferecer outra skill.

**Direção clara:** feche as decisões com o protocolo `grill-me`, perguntando **só o que muda
a arquitetura**. O resto, assuma com o padrão mais simples e diga o que assumiu, para o
usuário corrigir se quiser ("assumi lote diário; se precisar de tempo real, muda bastante").

## 3. Camada 1: o projeto

Siga o guia `project-design`: comece pelo resultado, percorra só as dimensões que o projeto
tem e apresente o fluxo, as fontes, os componentes e as rotinas. Espere o usuário
reconhecer o desenho, ou corrigi-lo, antes de seguir: a camada 2 sai dele.

## 4. Camada 2: o Claude Code

Carregue os guias de recursos:
```bash
python ${CLAUDE_PLUGIN_ROOT}/scripts/kb.py guide choosing-features anti-patterns
```

Derive as peças do desenho da camada 1. Para cada componente, rotina e processo, veja se há:

- fluxo que se repete o bastante para virar comando (rodar um pipeline, reprocessar um
  período, gerar o relatório)
- algo que precisa acontecer **sempre**, sem depender de lembrar (candidato a hook)
- trabalho volumoso cujo detalhe não precisa voltar (pesquisar uma fonte, revisar código)
- convenção que vale no projeto todo ou numa área (camadas de dados, nomes, testes)

Estes pontos precisam estar resolvidos antes da proposta, por pergunta, por fato do
projeto ou por suposição declarada. Não são um questionário:

- quem usa: só ele, um time, ou outras pessoas
- que segredo local o projeto terá (`.env`, token de API, credencial de banco). Este sempre
  vira pergunta quando o projeto fala com API, banco ou serviço. Com segredo, o `deny` de
  `Read` e `Edit` dele é a recomendação padrão, mesmo que o usuário não tenha pedido nada
  "sempre"; se ele recusar, o risco vai para **Descartado**
- que decisão já está tomada e não deve ser revisitada

Com a fronteira vazia, apresente:

1. Um diagrama em texto do fluxo:
   ```
   Usuário
     ├─► /skill-a ──► agente-x ──► resumo
     └─► hook PostToolUse ──► lint
   ```
2. Para cada peça: o que faz, que parte da camada 1 atende, a alternativa descartada e
   por quê, e o modelo (agente) ou quem chama (skill)
3. O custo de contexto fixo que a estrutura adiciona, peça por peça

Mínimo necessário: cada peça resolve um problema que o usuário confirmou. Nada
especulativo.

## 5. Feche

Entregue o "Entendimento compartilhado" do protocolo, sem tools nesse turno, com as
**Decisões** separadas em **Projeto** e **Claude Code**. No **Próximo passo**, ofereça as
duas coisas, que o usuário pode aceitar, recusar ou trocar:

- salvar o desenho do projeto num documento. Sugira `docs/architecture.md` na pasta do
  projeto, e o usuário escolhe outro caminho se quiser
- `/claudin:create-project` para gerar a estrutura Claude Code a partir deste desenho

Se ele aceitar o documento, escreva-o com este modelo, só com as seções que o desenho
tem, e mostre o caminho:

```markdown
# Arquitetura: <nome do projeto>

<Objetivo em 2 ou 3 frases: o que entrega, para quem, com que frequência.>

## Fluxo

<diagrama em texto da camada 1>

## Fontes de dados

| Fonte | O que traz | Frequência | Acesso |

## Componentes

| Componente | Responsabilidade | Tecnologia |

## Rotinas

| Rotina | Quando roda | O que faz | Se falhar |

## Decisões

| Decisão | Por quê | Alternativa descartada |

## Para depois

- <item e motivo>
```
