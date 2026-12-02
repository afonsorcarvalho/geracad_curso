# -*- coding: utf-8 -*-

import sys
from datetime import date
from unittest import mock

from odoo.exceptions import UserError
from odoo.tests import tagged

from ..wizard.importar_feriados_wizard import coletar_feriados_oficiais
from .common import FeriadoCommon


@tagged('post_install', '-at_install')
class TestImportarFeriados(FeriadoCommon):

    def test_coleta_ma_2027(self):
        itens = coletar_feriados_oficiais(2027, 'MA')
        esperadas = {
            date(2027, 1, 1), date(2027, 3, 26), date(2027, 4, 21),
            date(2027, 5, 1), date(2027, 7, 28), date(2027, 9, 7),
            date(2027, 10, 12), date(2027, 11, 2), date(2027, 11, 15),
            date(2027, 11, 20), date(2027, 12, 25),
        }
        self.assertEqual({i[0] for i in itens}, esperadas)
        self.assertEqual(len(itens), len(esperadas))
        for data, nome, tipo in itens:
            self.assertEqual(
                tipo, 'estadual' if data == date(2027, 7, 28) else 'nacional')
        self.assertEqual([i[0] for i in itens], sorted(i[0] for i in itens))

    def test_coleta_sem_uf(self):
        itens = coletar_feriados_oficiais(2027, False)
        self.assertNotIn(date(2027, 7, 28), {i[0] for i in itens})
        self.assertEqual(len(itens), 10)

    def test_coleta_uf_invalida_vira_so_nacionais(self):
        itens = coletar_feriados_oficiais(2027, 'XX')
        self.assertEqual(len(itens), 10)

    def test_coleta_antes_2024_sem_consciencia_negra(self):
        itens = coletar_feriados_oficiais(2023, False)
        self.assertNotIn(date(2023, 11, 20), {i[0] for i in itens})

    def test_importar_idempotente_e_respeita_recesso(self):
        Feriado = self.env['geracad.curso.feriado']
        self.company.state_id = self.env.ref('base.state_br_ma')
        recesso = Feriado.create({
            'name': 'Recesso de fim de ano',
            'data_inicio': date(2027, 12, 20),
            'data_fim': date(2027, 12, 31),
            'company_id': self.company.id,
            'tipo': 'recesso',
        })
        wizard = self.env['geracad.curso.feriado.importar.wizard'].create({
            'ano': 2027,
            'company_ids': [(6, 0, self.company.ids)],
        })
        acao = wizard.action_importar()
        self.assertEqual(acao['tag'], 'display_notification')
        self.assertFalse(acao['params']['sticky'])
        self.assertEqual(
            acao['params']['message'], '10 feriados importados, 1 já existiam')
        proximo = acao['params']['next']
        self.assertEqual(proximo['type'], 'ir.actions.act_window')
        self.assertEqual(proximo['res_model'], 'geracad.curso.feriado')
        wizard.action_importar()
        importados = Feriado.search([
            ('company_id', '=', self.company.id),
            ('origem', '=', 'importado'),
            ('data_inicio', '>=', date(2027, 1, 1)),
            ('data_inicio', '<=', date(2027, 12, 31)),
        ])
        self.assertEqual(len(importados), 10)
        self.assertFalse(importados.filtered('data_fim'))
        self.assertFalse(importados.filtered('curso_turma_id'))
        self.assertEqual(recesso.data_fim, date(2027, 12, 31))
        self.assertEqual(recesso.data_inicio, date(2027, 12, 20))

    def test_importar_avisa_unidade_sem_estado(self):
        self.company.state_id = False
        wizard = self.env['geracad.curso.feriado.importar.wizard'].create({
            'ano': 2027,
            'company_ids': [(6, 0, self.company.ids)],
        })
        acao = wizard.action_importar()
        self.assertEqual(
            acao['params']['message'],
            '10 feriados importados, 0 já existiam '
            '(sem estado cadastrado: Unidade Teste Feriado A; '
            'só feriados nacionais)')

    def test_sem_biblioteca(self):
        wizard = self.env['geracad.curso.feriado.importar.wizard'].create({
            'ano': 2027,
            'company_ids': [(6, 0, self.company.ids)],
        })
        with mock.patch.dict(sys.modules, {'holidays': None}):
            with self.assertRaises(UserError) as ctx:
                wizard.action_importar()
        self.assertEqual(
            ctx.exception.args[0],
            'Biblioteca de feriados não instalada no servidor; '
            'cadastre manualmente ou peça ao suporte.')
