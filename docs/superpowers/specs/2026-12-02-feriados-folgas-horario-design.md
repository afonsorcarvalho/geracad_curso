# Feriados e dias sem aula no horário da turma — Design

Data: 2026-12-02 · Módulo: `geracad_curso` (Odoo 14, Python 3.7, Bootstrap 4)

## Intenção / porquê

A secretaria cadastra o horário semanal da turma (`geracad.curso.turma.horario`),
que é uma grade fixa por dia da semana, sem datas. Faltam duas coisas:

1. **Feriados** (nacional, estadual, municipal, recesso da escola): datas em que não
   há aula. Hoje não existem em lugar nenhum.
2. **Dias da semana sem aula** para a turma (ex.: turma não tem aula na quarta).
   Hoje o portal simplesmente esconde dia sem linhas — aluno não distingue
   "folga" de "horário incompleto".

O aluno, ao abrir o horário no portal, deve ver a **semana corrente** com os
feriados daquela semana já aplicados e os dias sem aula claramente sinalizados.

## Objetivos

- Cadastro de feriados por unidade (company), com turma opcional.
- Botão para importar feriados nacionais + estaduais de um ano, automaticamente.
- Marcação explícita de dias sem aula no horário.
- Portal mostra semana corrente com datas, feriados e folgas.

## Não-objetivos

- Navegar para outras semanas no portal (só semana corrente).
- Alterar o PDF semanal da turma (`action_horario_semanal_turma_report`) e a rota
  `/my/horarios/turma/<id>` (`portal_horarios_turma_publico`).
- Integrar com `geracad.curso.turma.disciplina.aulas` (aulas agendadas/frequência).
- Feriados municipais automáticos (nenhuma fonte confiável; cadastro manual).
- Consultar API externa em tempo de acesso ao portal.

## Anti-objetivos

- **Esquecer de cadastrar um dia nunca pode virar "Sem aula" no portal.** Folga só
  aparece se marcada explicitamente.
- Portal não pode quebrar se a biblioteca de feriados não estiver instalada.

## Restrições

- Odoo 14, Python 3.7 no container (`odoo:14.0`). Bootstrap 4 no portal.
- Multi-empresa: unidade = `res.company` (ex.: NETCOM - São Luís). Horário já tem
  `company_id`.
- Biblioteca `holidays` precisa de versão compatível com Python 3.7 e tem que ser
  adicionada ao ambiente de produção (Dockerfile/requirements). Import deve ser
  lazy (dentro do método), nunca no topo do módulo.

## Abordagens consideradas

- **A. Modelo próprio `geracad.curso.feriado` em `geracad_curso`** — escolhida.
  Tudo no módulo onde horário e portal já vivem; tela sob medida para secretaria.
- B. `resource.calendar.leaves` nativo — exige calendário de trabalho por unidade,
  extensão para turma, tela genérica e confusa. Só compensaria se RH usasse os
  mesmos feriados, o que não ocorre.
- C. Módulo separado `geracad_feriados` — portal do horário está em `geracad_curso`,
  ficariam acoplados de qualquer jeito; mais um deploy sem ganho.

## Design (decidido com o user)

### 1. Modelo `geracad.curso.feriado`

Campos:
- `name` (Char, obrigatório) — ex.: "Imaculada Conceição".
- `data_inicio` (Date, obrigatório).
- `data_fim` (Date, opcional). Vazio = feriado de um dia (`data_inicio`).
  Preenchido = período (ex.: recesso 20/12 a 05/01). Deve ser >= `data_inicio`.
- `company_id` (Many2one `res.company`, obrigatório, default empresa atual) — unidade.
- `curso_turma_id` (Many2one `geracad.curso.turma`, opcional). Vazio = vale para
  toda a unidade; preenchido = vale só para essa turma.
- `origem` (Selection: `importado` / `manual`, default `manual`, readonly na tela).
- `tipo` (Selection: `nacional` / `estadual` / `municipal` / `recesso` / `outro`).

Regras:
- Feriado se aplica a um horário quando o intervalo [`data_inicio`, `data_fim` ou
  `data_inicio`] intersecta a semana exibida — cada dia do intervalo dentro da
  semana conta como feriado — e
  (`curso_turma_id` = turma do horário) ou (`curso_turma_id` vazio e
  `company_id` = unidade do horário).
- Sem duplicata: não pode haver dois registros com intervalos sobrepostos para a
  mesma unidade + mesma turma (incluindo turma vazia).

Tela: menu **Cursos → Configuração → Feriados**. Lista editável ordenada por data
desc, filtros por ano/unidade/tipo, agrupar por mês (de `data_inicio`). Botão no topo da lista
**"Importar feriados do ano"**.

Permissões: secretaria e admin criam/editam/apagam; usuários internos leem;
portal/público leem (portal usa sudo no controller de qualquer forma).

### 2. Wizard "Importar feriados do ano"

- Campos: ano (default ano corrente; o user citou o caso de importar o ano
  seguinte), unidades (Many2many `res.company`, default empresa atual).
- Para cada unidade: usa biblioteca `holidays`, país BR, subdivisão = UF da
  unidade (`company.state_id.code`, ex.: MA). Sem UF → importa só nacionais.
- **Só feriados oficiais** (nacionais + estaduais). Pontos facultativos e datas
  parciais (Carnaval, Quarta de Cinzas, véspera de Natal/Ano Novo etc.) são
  descartados — decisão do user. Se a escola não tem aula no Carnaval, secretaria
  cadastra como recesso. Importados são sempre de um dia (`data_fim` vazio).
- Cria registros com `origem=importado`, `tipo` nacional/estadual; pula datas já
  cobertas por algum registro daquela unidade (sem turma). Rodar duas vezes não duplica.
- Ao final, mensagem: "X feriados importados, Y já existiam".
- Se `holidays` não importar: erro claro "Biblioteca de feriados não instalada no
  servidor; cadastre manualmente ou peça ao suporte". Cadastro manual segue ok.

### 3. Dias sem aula no horário

- Novos campos booleanos em `geracad.curso.turma.horario`: `sem_aula_segunda` …
  `sem_aula_domingo` (7), rotulados "Dias sem aula" no form.
- Constraint: não pode marcar "sem aula" num dia que tem linhas de horário.
- Estado de cada dia:
  - tem linhas → **tem aula**;
  - marcado → **Sem aula**;
  - vazio e não marcado → **Horário a definir**.
- Sábado e domingo vazios e não marcados são tratados como fora da grade (não
  aparecem no portal, não geram aviso).
- Form do horário: alerta amarelo no topo (computed) listando dias seg–sex vazios
  sem marcação: "Quarta-feira sem aulas e sem marcação de folga".

### 4. Portal `/my/horario/<matricula_id>`

- Calcula semana corrente (segunda a domingo) a partir de "hoje" no fuso do
  usuário (fallback `America/Fortaleza`).
- Cada dia exibido mostra nome + data (ex.: "Terça 08/12").
- Ordem de prioridade por dia:
  1. **Feriado** aplicável → card destacado com nome do feriado; **aulas daquele
     dia escondidas** (não riscadas — decisão do user).
  2. **Tem aula** → aulas como hoje.
  3. **Sem aula** (marcado) → "Sem aula".
  4. **Vazio não marcado** → "Horário a definir — procure a secretaria".
- Seg–sex sempre aparecem. Sáb/dom aparecem somente se tiverem linhas de horário
  (feriado em fim de semana sem aula não aparece; com aula, aparece como feriado).
- Se a turma não tem horário cadastrado, mantém mensagem atual.

Esboço:

```
Segunda 07/12          Terça 08/12  FERIADO         Quarta 09/12
08:30–11:30            Imaculada Conceição           Sem aula
Eletrônica Básica
Sala 504 · Sthayron

Quinta 10/12           Sexta 11/12
Horário a definir      08:30–11:30 ...
(procure a secretaria)
```

## Decisões do designer (sem consulta ao user)

- Unicidade com turma vazia: constraint Python (UNIQUE SQL trata NULL como distinto).
- "Sem aula" validado nos dois sentidos: bloqueia marcar folga em dia com linhas e
  criar linha em dia marcado como sem aula.
- "Admin" = `group_geracad_curso_administrator` + `base.group_system`.
- Menu sob `geracad_curso.configuracao` (já existe).

## Deixado para o builder

- Versão exata da `holidays` compatível com Python 3.7 (verificar no container) e
  como adicioná-la ao Dockerfile/requirements de produção.
- Mapeamento de feriado da lib → `tipo` (nacional vs estadual) e como filtrar
  facultativos (categoria da lib, se a versão tiver; senão lista de nomes),
  conforme API da versão escolhida.
- Estilo visual dos cards (seguir o template atual, Bootstrap 4).
- Nomes de XML ids, organização de arquivos.
- Testes: lógica de "estado do dia" e aplicação de feriados em método do modelo
  (testável), não espalhada no QWeb.
