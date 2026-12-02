# Feriados e dias sem aula no horário — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cadastro de feriados (com importação automática), marcação explícita de dias sem aula no horário da turma, e portal do aluno mostrando a semana corrente com feriados/folgas.

**Architecture:** Novo modelo `geracad.curso.feriado` + wizard de importação (lib `holidays`, import lazy) em `geracad_curso`. Horário ganha 7 booleanos `sem_aula_*` e um método `_estado_semana(data_ref)` que concentra toda a regra de exibição; controller e QWeb do portal só consomem esse método.

**Tech Stack:** Odoo 14, Python 3.7.3, Bootstrap 4 (portal), `holidays==0.27.1`.

**Spec:** `docs/superpowers/specs/2026-12-02-feriados-folgas-horario-design.md`

## Global Constraints

- Módulo: `/home/afonso/docker/odoo_geracad/addons/geracad_curso` — repo git próprio (branch `master`, deploy por `master`). Trabalhar no branch `feat/feriados` criado a partir de `master`; commitar sempre com `git -C /home/afonso/docker/odoo_geracad/addons/geracad_curso`. Nunca `git add -A`/`.`; adicionar arquivos por caminho. Ignorar `__pycache__/`, `.vscode/`.
- Commits em inglês, Conventional Commits, terminando com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Python 3.7: sem walrus, sem `dict | dict`, sem `list[...]` em anotações.
- `holidays` importado **só dentro** do método do wizard (`try: import holidays except ImportError: raise UserError(...)`). **Não** colocar em `external_dependencies` do manifest (bloquearia instalação do módulo em prod sem a lib).
- Mensagem quando a lib falta, literal: `Biblioteca de feriados não instalada no servidor; cadastre manualmente ou peça ao suporte.`
- Textos do portal, literais: `Sem aula`, `Horário a definir — procure a secretaria`, badge `FERIADO`.
- Texto do aviso no form, por dia: `<Nome do dia> sem aulas e sem marcação de folga` (ex.: `Quarta-feira sem aulas e sem marcação de folga`), vários dias unidos por `; `.
- Fuso para "hoje" no portal: `request.env.user.tz or 'America/Fortaleza'`.
- Grupos com escrita em feriado: `geracad_curso.group_geracad_curso_secretaria`, `geracad_curso.group_geracad_curso_administrator`, `base.group_system`. Leitura: `base.group_user`, `base.group_portal`.

### Como rodar testes (local)

DB local `odoo-geracad` já tem `geracad_curso` instalado. Subir db: `docker compose -f /home/afonso/docker/odoo_geracad/docker-compose.yml up -d db`. Rodar:

```bash
cd /home/afonso/docker/odoo_geracad && timeout 1200 docker compose run --rm -T --user root --entrypoint bash web -c \
 "pip3 install -q holidays==0.27.1 && su odoo -s /bin/bash -c '/entrypoint.sh odoo -d odoo-geracad -u geracad_curso --test-enable --test-tags /geracad_curso --stop-after-init --http-port 8099 --log-level=test'" 2>&1 | grep -E "ERROR|FAIL|Ran |tests|Traceback|Error" | tail -40
```

Sucesso = nenhuma linha `ERROR`/`FAIL` vinda de `odoo.addons.geracad_curso.tests`. Warnings preexistentes de views/constraints SQL são esperados. (Se `su odoo` falhar por permissão, rodar tudo como root: só tests locais.)

## Review Focus

1. **Feriado de turma e de unidade no mesmo dia** → portal mostra o da turma (mais específico); não duplica card. Teste em Task 1 (`test_turma_vence_unidade`).
2. **Feriado de outra unidade ou de outra turma** → não aparece no horário. Teste em Task 1 (`test_outra_unidade_e_outra_turma_ignoradas`).
3. **Recesso que começa antes da semana e termina dentro dela** → só os dias dentro da semana viram feriado. Teste em Task 3 (`test_recesso_cruzando_semana`).
4. **Importar duas vezes / importar ano em que já há recesso manual cobrindo a data** → não duplica e não estoura a constraint de sobreposição. Teste em Task 2 (`test_importar_idempotente_e_respeita_recesso`).
5. **Dia útil vazio e sem marcação** → nunca vira "Sem aula": estado `a_definir`. Teste em Task 3 (`test_dia_vazio_nao_marcado_a_definir`).

---

### Task 1: Modelo `geracad.curso.feriado` (cadastro, regras, tela, menu)

**Files:**
- Create: `models/geracad_curso_feriado.py`
- Modify: `models/__init__.py` (importar)
- Create: `views/geracad_curso_feriado_view.xml` (tree editável, form, search, action, menuitem sob `geracad_curso.configuracao`)
- Modify: `__manifest__.py` (data: view nova, após `views/geracad_curso_view.xml` que define `geracad_curso.configuracao`)
- Modify: `security/ir.model.access.csv`
- Create: `tests/__init__.py`, `tests/common.py`, `tests/test_feriado.py`
- Also commit: `docs/superpowers/specs/2026-12-02-feriados-folgas-horario-design.md`, `docs/superpowers/plans/2026-12-02-feriados-folgas-horario.md`

**Interfaces:**
- Produces:
  - Modelo `geracad.curso.feriado`, `_order = 'data_inicio desc'`, campos: `name` Char req; `data_inicio` Date req; `data_fim` Date; `company_id` M2o `res.company` req default `self.env.company`; `curso_turma_id` M2o `geracad.curso.turma`; `origem` Selection `[('manual','Manual'),('importado','Importado')]` default `manual`; `tipo` Selection `[('nacional','Nacional'),('estadual','Estadual'),('municipal','Municipal'),('recesso','Recesso'),('outro','Outro')]` default `outro`.
  - `@api.model _feriados_no_periodo(self, company, turma, date_from, date_to) -> dict` — chave `datetime.date`, valor registro `geracad.curso.feriado` (1 registro). Cobre todos os dias de `[date_from, date_to]` tocados por feriados da `company` sem turma ou da `turma`. Turma vence unidade no mesmo dia. `turma` pode ser vazio (recordset vazio/False).
  - `tests/common.py`: `class FeriadoCommon(SavepointCase)` com `cls.company`, `cls.outra_company`, `cls.turma`, `cls.outra_turma` (da `cls.company`), `cls.horario` (`geracad.curso.turma.horario` da `cls.turma`), e `cls.disciplina`, `cls.professor` (partner `e_professor=True`), `cls.sala` para linhas. Criar com os campos obrigatórios que os modelos existentes exigirem (descobrir lendo `models/`).

- [ ] **Step 1: Criar branch** `git -C .../geracad_curso checkout -b feat/feriados`.
- [ ] **Step 2: Escrever testes** em `tests/test_feriado.py` (tag `post_install`, `-at_install`):
  - `test_data_fim_antes_inicio_bloqueia`: criar com `data_inicio=2027-12-10`, `data_fim=2027-12-09` → `ValidationError`.
  - `test_sobreposicao_mesma_unidade_bloqueia`: recesso `2027-12-20..2028-01-05` (sem turma) + feriado `2027-12-25` sem turma mesma company → `ValidationError`.
  - `test_sobreposicao_permitida_turma_vs_unidade_e_outra_unidade`: mesmo recesso + `2027-12-25` com `curso_turma_id=turma` → ok; `2027-12-25` em `outra_company` → ok.
  - `test_periodo_expande_dias`: recesso `2027-12-20..2027-12-23`; `_feriados_no_periodo(company, turma, 2027-12-22, 2027-12-26)` → chaves exatamente `{2027-12-22, 2027-12-23}`.
  - `test_turma_vence_unidade`: unidade `2027-12-08` "Imaculada Conceição" + turma `2027-12-08` "Evento turma" → `res[date(2027,12,8)].name == 'Evento turma'`.
  - `test_outra_unidade_e_outra_turma_ignoradas`: feriado em `outra_company` e feriado de `outra_turma` no mesmo dia → `_feriados_no_periodo(company, turma, ...)` vazio.
- [ ] **Step 3: Rodar** (comando em Global Constraints) → FAIL (modelo inexistente).
- [ ] **Step 4: Implementar** modelo, `@api.constrains('data_inicio','data_fim')` (fim ≥ início) e `@api.constrains('data_inicio','data_fim','company_id','curso_turma_id')` sobreposição por busca (mesma company e mesmo `curso_turma_id`, inclusive ambos vazios; fim efetivo = `data_fim or data_inicio`). Mensagens em pt-BR. Views: tree `editable="top"` com todos os campos (`origem` readonly, `company_id` groups multi_company), search com filtros por tipo, group by unidade/tipo/mês (`data_inicio:month`), filtro "Este ano". Menu "Feriados" em Configuração. ACL conforme Global Constraints.
- [ ] **Step 5: Rodar** → PASS.
- [ ] **Step 6: Commit** `feat(feriado): holiday model with overlap rules and menu` (incluir spec + plan).

### Task 2: Wizard "Importar feriados do ano"

**Files:**
- Create: `wizard/importar_feriados_wizard.py`, `wizard/importar_feriados_wizard.xml`
- Modify: `wizard/__init__.py`, `__manifest__.py`, `security/ir.model.access.csv`, `views/geracad_curso_feriado_view.xml` (menuitem do wizard)
- Modify (repo pai, arquivo untracked; não commitar): `/home/afonso/docker/odoo_geracad/requirements.txt` → linha `holidays==0.27.1`
- Create: `tests/test_importar_feriados.py`

**Interfaces:**
- Consumes: `geracad.curso.feriado` (Task 1).
- Produces:
  - Função de módulo `coletar_feriados_oficiais(ano, uf) -> list` de tuplas `(datetime.date, name: str, tipo: 'nacional'|'estadual')`, ordenada por data. `uf` pode ser falsy → só nacionais.
  - TransientModel `geracad.curso.feriado.importar.wizard`: `ano` Integer default ano corrente; `company_ids` M2m `res.company` default `self.env.company`; `action_importar(self) -> dict` (ação `ir.actions.client` tag `display_notification`, `sticky: False`, mensagem `"%d feriados importados, %d já existiam"`).

Regra de `coletar_feriados_oficiais` (lib 0.27.1 não tem `categories`):
- nacionais = `holidays.Brazil(years=ano)`; estado = `holidays.Brazil(subdiv=uf, years=ano)`; estadual = datas do estado ausentes nas nacionais.
- Descartar por nome exato: `Carnaval`, `Início da Quaresma`, `Dia do Servidor Público`, `Véspera de Natal`, `Véspera de Ano-Novo`, `Corpus Christi`.
- Se `ano >= 2024` e `date(ano,11,20)` ausente: acrescentar `(date(ano,11,20), 'Dia Nacional de Zumbi e da Consciência Negra', 'nacional')`.
- UF inválida para a lib → tratar como sem UF (só nacionais), não levantar erro.
- UF da unidade: `company.state_id.code`.

`action_importar`: para cada company e cada item, pular se já existe `geracad.curso.feriado` da company **sem turma** cobrindo a data (`data_inicio <= d <= coalesce(data_fim, data_inicio)`); senão criar com `origem='importado'`, `data_fim` vazio.

- [ ] **Step 1: Testes** (`tests/test_importar_feriados.py`):
  - `test_coleta_ma_2027`: datas retornadas == `{01-01, 03-26, 04-21, 05-01, 07-28, 09-07, 10-12, 11-02, 11-15, 11-20, 12-25}` de 2027; `07-28` tipo `estadual`, demais `nacional`.
  - `test_coleta_sem_uf`: `coletar_feriados_oficiais(2027, False)` não contém `2027-07-28`; tem 10 itens.
  - `test_importar_idempotente_e_respeita_recesso`: company com `state_id` = MA (`base.state_br_ma`); criar recesso manual sem turma `2027-12-20..2027-12-31`; rodar wizard 2×; contagem de feriados `origem='importado'` da company em 2027 == 10 (25/12 coberto pelo recesso); recesso intacto; sem `ValidationError`.
  - `test_sem_biblioteca`: patch `builtins.__import__` (ou `sys.modules['holidays'] = None`) → `action_importar` levanta `UserError` com a mensagem literal.
- [ ] **Step 2: Rodar** → FAIL.
- [ ] **Step 3: Implementar** wizard, view (form com `ano`, `company_ids` widget many2many_tags, botões Importar/Cancelar), entrada "Importar feriados do ano": menuitem em Configuração logo abaixo de "Feriados", apontando para a action do wizard (lista do Odoo 14 não tem botão de topo sem JS; não escrever JS). Adicionar `holidays==0.27.1` ao requirements.txt do repo pai.
- [ ] **Step 4: Rodar** → PASS.
- [ ] **Step 5: Commit** `feat(feriado): import official BR holidays wizard`.

### Task 3: Dias sem aula + estado da semana no horário

**Files:**
- Modify: `models/geracad_curso_turma_horario.py`
- Modify: `views/geracad_curso_turma_horario_view.xml` (form)
- Create: `tests/test_horario_semana.py`

**Interfaces:**
- Consumes: `_feriados_no_periodo` (Task 1).
- Produces:
  - Constante de módulo `SEM_AULA_FIELDS = {'0': 'sem_aula_segunda', '1': 'sem_aula_terca', '2': 'sem_aula_quarta', '3': 'sem_aula_quinta', '4': 'sem_aula_sexta', '5': 'sem_aula_sabado', '6': 'sem_aula_domingo'}`; 7 Boolean com esses nomes em `geracad.curso.turma.horario`, labels `Segunda-feira`… e `tracking=True`.
  - Campo computado não armazenado `aviso_dias_indefinidos` (Char).
  - `_estado_semana(self, data_ref) -> list` de dicts, um por dia exibido, ordem seg→dom: `{'dia': '0'..'6', 'nome': 'Segunda-feira', 'data': datetime.date, 'estado': 'feriado'|'aula'|'sem_aula'|'a_definir', 'feriado': registro feriado ou False, 'linhas': recordset de linhas ordenado por hora_inicio}`. Semana = segunda..domingo contendo `data_ref`. Prioridade: feriado > aula > sem_aula > a_definir. Sáb/dom só entram na lista se tiverem linhas. Feriados via `_feriados_no_periodo(self.company_id, self.curso_turma_id, seg, dom)`.

- [ ] **Step 1: Testes** (`tests/test_horario_semana.py`, usa `FeriadoCommon`; semana de referência `data_ref = date(2027,12,8)` → seg 06/12 … dom 12/12):
  - `test_dia_vazio_nao_marcado_a_definir`: horário só com linha na segunda → quarta `estado == 'a_definir'`; texto `aviso_dias_indefinidos` contém `Quarta-feira sem aulas e sem marcação de folga` e não menciona Sábado/Domingo.
  - `test_sem_aula_marcado`: `sem_aula_quarta=True` → quarta `sem_aula`; aviso não cita quarta.
  - `test_bloqueia_marcar_dia_com_aula`: linha na sexta, `write({'sem_aula_sexta': True})` → `ValidationError`.
  - `test_bloqueia_linha_em_dia_marcado`: `sem_aula_quarta=True`, criar linha `dia_semana='2'` → `ValidationError`.
  - `test_feriado_esconde_aula`: linha na quarta + feriado unidade `2027-12-08` → quarta `estado=='feriado'`, `feriado.name` correto.
  - `test_recesso_cruzando_semana`: recesso `2027-12-01..2027-12-07` → seg e ter `feriado`, quarta não.
  - `test_fim_de_semana`: sem linhas sáb/dom → lista tem 5 dias; com linha no sábado → 6 dias, sábado `aula`; datas corretas (`2027-12-06`…).
- [ ] **Step 2: Rodar** → FAIL.
- [ ] **Step 3: Implementar** campos, `@api.constrains(*SEM_AULA_FIELDS.values(), 'todos_horarios_ids')` no horário e `@api.constrains('dia_semana','horario_id')` na linha (mensagem: `"<Dia> está marcado como sem aula; desmarque antes de cadastrar aulas nesse dia."` / `"<Dia> tem aulas cadastradas; não pode ser marcado como sem aula."`), compute do aviso (só seg–sex), `_estado_semana`. Form: bloco `<div class="alert alert-warning" role="alert" attrs="{'invisible': [('aviso_dias_indefinidos','=',False)]}">` com o campo, acima do `<group>`; group "Dias sem aula" com os 7 booleanos (2 colunas).
- [ ] **Step 4: Rodar** → PASS.
- [ ] **Step 5: Commit** `feat(horario): explicit no-class days and weekly state`.

### Task 4: Portal do aluno mostra semana corrente

**Files:**
- Modify: `controllers/portal.py` (`portal_matricula_horario`, ~linhas 307–361)
- Modify: `views/geracad_curso_portal_templates.xml` (`portal_matricula_horario_template`, ~linhas 350–450)

**Interfaces:**
- Consumes: `horario._estado_semana(data_ref)` (Task 3).
- Produces: valores do template: `semana` (lista de Task 3), `hoje` (date). Remover `dias_semana` do controller/template desta rota apenas (rota `/my/horarios/turma/<id>` e PDF intocados).

- [ ] **Step 1: Implementar controller**: `hoje = fields.Date.context_today(request.env.user.with_context(tz=request.env.user.tz or 'America/Fortaleza'))`; `semana = horario.sudo()._estado_semana(hoje) if horario else []`.
- [ ] **Step 2: Implementar template**: cada card mostra `nome` + `data` formatada `dd/mm`; por estado: `feriado` → card destacado (ex.: `border-danger`), badge `FERIADO`, nome do feriado, **sem aulas**; `aula` → layout atual das linhas; `sem_aula` → `Sem aula` (texto muted); `a_definir` → `Horário a definir — procure a secretaria` (warning). Dia == `hoje` com destaque leve. Manter mensagem atual quando não há horário.
- [ ] **Step 3: Verificar** rodando a suíte (Global Constraints) → PASS (nada quebrou) e checagem manual: subir web local (`docker compose up -d web`, porta 8071), logar como um aluno com matrícula numa turma com horário (ou criar via shell), abrir `/my/horario/<matricula_id>` e confirmar os 4 estados com feriado de teste na semana atual. Screenshot via playwright. Apagar dados de teste criados.
- [ ] **Step 4: Commit** `feat(portal): weekly schedule with holidays and no-class days`.

### Task 5: Fechamento

- [ ] **Step 1:** Rodar suíte completa → PASS. Bump `'version'` do manifest para `'14.0.1.1'`.
- [ ] **Step 2:** Commit `chore(geracad_curso): bump version for holidays feature`.
- [ ] **Step 3:** Não fazer merge em `master` nem deploy — reportar ao user (deploy exige `pip3 install holidays==0.27.1` no container de prod, e prod é `-u geracad_curso`).
