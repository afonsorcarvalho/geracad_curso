# -*- coding: utf-8 -*-

from datetime import date

from odoo import models, fields, _
from odoo.exceptions import UserError

# Datas facultativas/comemorativas que a biblioteca devolve mas que não
# são feriados com suspensão de aulas.
NOMES_DESCARTADOS = frozenset([
    'Carnaval',
    'Início da Quaresma',
    'Dia do Servidor Público',
    'Véspera de Natal',
    'Véspera de Ano-Novo',
    'Corpus Christi',
])

MSG_SEM_BIBLIOTECA = (
    'Biblioteca de feriados não instalada no servidor; '
    'cadastre manualmente ou peça ao suporte.')


def coletar_feriados_oficiais(ano, uf):
    """
    Retorna lista de (date, nome, tipo) ordenada por data, com os feriados
    nacionais e (se `uf` válida) estaduais do ano. `tipo` é 'nacional' ou
    'estadual'. UF vazia ou desconhecida pela biblioteca: só nacionais.
    """
    import holidays

    nacionais = holidays.Brazil(years=ano)
    estaduais = {}
    if uf:
        try:
            estado = holidays.Brazil(subdiv=uf.upper(), years=ano)
        except NotImplementedError:
            estado = {}
        estaduais = {d: n for d, n in estado.items() if d not in nacionais}

    itens = []
    for data, nome in nacionais.items():
        if nome not in NOMES_DESCARTADOS:
            itens.append((data, nome, 'nacional'))
    for data, nome in estaduais.items():
        if nome not in NOMES_DESCARTADOS:
            itens.append((data, nome, 'estadual'))

    # A biblioteca 0.27.1 não traz o 20/11 (Consciência Negra, nacional desde 2024).
    consciencia = date(ano, 11, 20)
    if ano >= 2024 and consciencia not in nacionais and consciencia not in estaduais:
        itens.append((
            consciencia,
            'Dia Nacional de Zumbi e da Consciência Negra',
            'nacional'))

    itens.sort(key=lambda item: item[0])
    return itens


class ImportarFeriadosWizard(models.TransientModel):
    _name = 'geracad.curso.feriado.importar.wizard'
    _description = 'Importar feriados do ano'

    ano = fields.Integer(
        string='Ano', required=True,
        default=lambda self: fields.Date.context_today(self).year)
    company_ids = fields.Many2many(
        'res.company',
        string='Unidades',
        required=True,
        default=lambda self: self.env.company)

    def action_importar(self):
        self.ensure_one()
        try:
            import holidays  # noqa: F401
        except ImportError:
            raise UserError(_(MSG_SEM_BIBLIOTECA))

        Feriado = self.env['geracad.curso.feriado']
        criados = 0
        existentes = 0
        sem_estado = []
        for company in self.company_ids:
            uf = company.state_id.code
            if not uf:
                sem_estado.append(company.name)
            for data, nome, tipo in coletar_feriados_oficiais(self.ano, uf):
                coberto = Feriado.sudo().search([
                    ('company_id', '=', company.id),
                    ('curso_turma_id', '=', False),
                    ('data_inicio', '<=', data),
                    '|',
                    ('data_fim', '>=', data),
                    '&', ('data_fim', '=', False), ('data_inicio', '=', data),
                ], limit=1)
                if coberto:
                    existentes += 1
                    continue
                Feriado.create({
                    'name': nome,
                    'data_inicio': data,
                    'company_id': company.id,
                    'tipo': tipo,
                    'origem': 'importado',
                })
                criados += 1

        message = _('%d feriados importados, %d já existiam') % (criados, existentes)
        if sem_estado:
            message += _(' (sem estado cadastrado: %s; só feriados nacionais)') % (
                ', '.join(sem_estado))

        acao_lista = self.env.ref(
            'geracad_curso.geracad_curso_feriado_action_window').read()[0]
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': message,
                'sticky': False,
                'next': acao_lista,
            },
        }
