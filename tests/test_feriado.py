# -*- coding: utf-8 -*-

from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import FeriadoCommon


@tagged('post_install', '-at_install')
class TestFeriado(FeriadoCommon):

    def _feriado(self, name, inicio, fim=False, company=None, turma=None, **kw):
        vals = {
            'name': name,
            'data_inicio': inicio,
            'data_fim': fim,
            'company_id': (company or self.company).id,
            'curso_turma_id': turma.id if turma else False,
        }
        vals.update(kw)
        return self.env['geracad.curso.feriado'].create(vals)

    def test_data_fim_antes_inicio_bloqueia(self):
        with self.assertRaises(ValidationError):
            self._feriado('Invertido', date(2027, 12, 10), date(2027, 12, 9))

    def test_sobreposicao_mesma_unidade_bloqueia(self):
        self._feriado('Recesso', date(2027, 12, 20), date(2028, 1, 5), tipo='recesso')
        with self.assertRaises(ValidationError):
            self._feriado('Natal', date(2027, 12, 25))

    def test_sobreposicao_ordem_inversa_bloqueia(self):
        self._feriado('Natal', date(2027, 12, 25))
        with self.assertRaises(ValidationError):
            self._feriado('Recesso', date(2027, 12, 20), date(2027, 12, 31), tipo='recesso')

    def test_sobreposicao_permitida_turma_vs_unidade_e_outra_unidade(self):
        self._feriado('Recesso', date(2027, 12, 20), date(2028, 1, 5), tipo='recesso')
        self._feriado('Natal turma', date(2027, 12, 25), turma=self.turma)
        self._feriado('Natal outra unidade', date(2027, 12, 25), company=self.outra_company)

    def test_periodo_expande_dias(self):
        feriado = self._feriado('Recesso', date(2027, 12, 20), date(2027, 12, 23), tipo='recesso')
        res = self.env['geracad.curso.feriado']._feriados_no_periodo(
            self.company, self.turma, date(2027, 12, 22), date(2027, 12, 26))
        self.assertEqual(set(res), {date(2027, 12, 22), date(2027, 12, 23)})
        self.assertEqual(res[date(2027, 12, 22)], feriado)

    def test_turma_vence_unidade(self):
        self._feriado('Imaculada Conceição', date(2027, 12, 8))
        self._feriado('Evento turma', date(2027, 12, 8), turma=self.turma)
        res = self.env['geracad.curso.feriado']._feriados_no_periodo(
            self.company, self.turma, date(2027, 12, 6), date(2027, 12, 12))
        self.assertEqual(res[date(2027, 12, 8)].name, 'Evento turma')

    def test_outra_unidade_e_outra_turma_ignoradas(self):
        self._feriado('Outra unidade', date(2027, 12, 8), company=self.outra_company)
        self._feriado('Outra turma', date(2027, 12, 8), turma=self.outra_turma)
        res = self.env['geracad.curso.feriado']._feriados_no_periodo(
            self.company, self.turma, date(2027, 12, 6), date(2027, 12, 12))
        self.assertEqual(res, {})

    def test_turma_vazia_considera_so_unidade(self):
        self._feriado('Unidade', date(2027, 12, 8))
        self._feriado('Turma', date(2027, 12, 9), turma=self.turma)
        res = self.env['geracad.curso.feriado']._feriados_no_periodo(
            self.company, self.env['geracad.curso.turma'], date(2027, 12, 6), date(2027, 12, 12))
        self.assertEqual(set(res), {date(2027, 12, 8)})
