# Desenho do projeto

Guia da primeira camada do `design`: o sistema em si, antes da estrutura Claude Code.
Não deriva da doc do Claude Code; é prática de engenharia. Aqui não há página para citar,
então cada recomendação vem com o porquê.

## Comece pelo resultado

Antes de falar de tecnologia, entenda o que o projeto entrega: que pergunta responde ou
que decisão apoia, para quem e com que frequência. Os dados, os pipelines e as telas
saem daí, de trás para a frente. Começar pela ferramenta ("quero usar Airflow") desenha
o meio sem saber o fim.

## Dimensões

Percorra só as que o projeto tem. Um script de alerta pessoal não tem frontend nem
processo de aprovação; não invente essas peças.

| Dimensão | O que resolver |
|---|---|
| Objetivo e consumidores | Que pergunta ou decisão, quem consome a saída, com que frequência |
| Dados | Fontes (API, arquivo, site, digitação manual), frequência de atualização, quanto histórico, se o dado é revisado depois de publicado, termos de uso, credencial de acesso |
| Ingestão e pipelines | Lote ou evento; carga incremental ou cheia; se rodar duas vezes dá o mesmo resultado; como reprocessar um período; dependência entre pipelines |
| Armazenamento e modelo | Arquivo ou banco; camadas (bruto, tratado, pronto para uso); chaves e granularidade; guardar versões quando o dado é revisado |
| Lógica e cálculos | Transformações, indicadores e modelos; onde moram (código, SQL, notebook) |
| Backend e serviços | Se precisa de API ou serviço rodando, e quem o chama |
| Frontend e saídas | Relatório, dashboard, notebook, alerta, planilha, e-mail |
| Rotinas e agendamento | O que roda sozinho, quando, o que dispara; calendário (dias úteis, feriados, fuso) |
| Operação | O que acontece quando falha, como alguém fica sabendo, logs, checagem de qualidade do dado |
| Segurança | Segredos, quem acessa o quê, o que não pode sair da máquina |
| Processos humanos | O que continua manual, quem revisa ou aprova, em que momento |

## O que perguntar e o que supor

Pergunte só o que muda a arquitetura. Costumam mudar: de onde vem o dado e como se acessa,
a frequência (diário ou tempo real), quem consome além do usuário, e o que precisa
acontecer sem ninguém olhando.

O resto, suponha o mais simples e diga o que supôs: um usuário, lote diário, armazenamento
que o usuário já tem ou arquivos locais, sem API, saída em relatório ou notebook.

Stack de projeto existente é fato: leia os manifestos. Em projeto novo, prefira o que o
usuário já usa e domina; proponha outra coisa só quando o ganho for claro, dizendo qual.

## Como apresentar

1. Um diagrama em texto do fluxo:
   ```
   fontes ──► ingestão ──► bruto ──► tratamento ──► pronto ──► relatório
                                                          └──► alerta
   ```
2. Tabelas curtas: fontes de dados, componentes (responsabilidade e tecnologia) e rotinas
   (quando roda, o que faz, o que acontece se falhar)
3. O que fica para depois, com o motivo

Mostre o desenho e espere o usuário reconhecê-lo antes de passar para a camada do Claude
Code: ela deriva deste desenho.

## O que não propor

- **Tudo de uma vez:** sugira uma primeira fatia que atravessa o fluxo inteiro (uma fonte,
  um resultado) antes de cobrir todas as fontes
- **Infra maior que o problema:** orquestrador para três tarefas agendadas, microsserviços
  para um usuário, streaming para dado que muda uma vez por dia
- **Pipeline sem reprocessamento:** todo pipeline precisa de um jeito de refazer um
  período sem duplicar dado
- **Falha silenciosa:** rotina agendada sem aviso de erro parece funcionar até alguém
  precisar do dado
