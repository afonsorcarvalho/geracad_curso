# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class GeracadCursoFeriado(models.Model):
    """
    Feriados, recessos e dias sem aula. Pode valer para toda a unidade
    (sem turma) ou para uma turma específica.
    """
    _name = "geracad.curso.feriado"
    _description = "Feriados e Recessos"
    _order = "data_inicio desc"

    name = fields.Char(string="Descrição", required=True)
    data_inicio = fields.Date(string="Data Início", required=True)
    data_fim = fields.Date(
        string="Data Fim",
        help="Deixe em branco para feriado de um único dia.")
    company_id = fields.Many2one(
        'res.company',
        string="Unidade",
        required=True,
        default=lambda self: self.env.company)
    curso_turma_id = fields.Many2one(
        'geracad.curso.turma',
        string="Turma",
        help="Em branco: vale para toda a unidade. Preenchido: vale só para a turma.")
    origem = fields.Selection(
        [('manual', 'Manual'), ('importado', 'Importado')],
        string="Origem",
        default='manual')
    tipo = fields.Selection(
        [('nacional', 'Nacional'),
         ('estadual', 'Estadual'),
         ('municipal', 'Municipal'),
         ('recesso', 'Recesso'),
         ('outro', 'Outro')],
        string="Tipo",
        default='outro')

    @api.constrains('data_inicio', 'data_fim')
    def _check_datas(self):
        for rec in self:
            if rec.data_inicio and rec.data_fim and rec.data_fim < rec.data_inicio:
                raise ValidationError(_("A data fim não pode ser anterior à data início."))

    @api.constrains('data_inicio', 'data_fim', 'company_id', 'curso_turma_id')
    def _check_sobreposicao(self):
        for rec in self:
            if not rec.data_inicio:
                continue
            fim = rec.data_fim or rec.data_inicio
            outros = self.sudo().search([
                ('id', '!=', rec.id),
                ('company_id', '=', rec.company_id.id),
                ('curso_turma_id', '=', rec.curso_turma_id.id or False),
                ('data_inicio', '<=', fim),
                '|',
                ('data_fim', '>=', rec.data_inicio),
                '&', ('data_fim', '=', False), ('data_inicio', '>=', rec.data_inicio),
            ], limit=1)
            if outros:
                raise ValidationError(_(
                    "O período de \"%(nome)s\" se sobrepõe ao feriado \"%(outro)s\" "
                    "já cadastrado para o mesmo escopo (mesma unidade e mesma turma)."
                ) % {'nome': rec.name, 'outro': outros.name})

    @api.model
    def _feriados_no_periodo(self, company, turma, date_from, date_to):
        """
        Retorna {data: registro feriado} para cada dia de [date_from, date_to]
        coberto por um feriado da unidade (sem turma) ou da turma informada.
        Quando ambos cobrem o mesmo dia, o da turma prevalece.
        """
        escopo_turma = [False]
        if turma:
            escopo_turma.append(turma.id)
        feriados = self.search([
            ('company_id', '=', company.id),
            ('curso_turma_id', 'in', escopo_turma),
            ('data_inicio', '<=', date_to),
            '|',
            ('data_fim', '>=', date_from),
            '&', ('data_fim', '=', False), ('data_inicio', '>=', date_from),
        ])
        res = {}
        # unidade primeiro; os da turma sobrescrevem
        for feriado in feriados.sorted(key=lambda f: bool(f.curso_turma_id)):
            dia = max(feriado.data_inicio, date_from)
            fim = min(feriado.data_fim or feriado.data_inicio, date_to)
            while dia <= fim:
                res[dia] = feriado
                dia += timedelta(days=1)
        return res
