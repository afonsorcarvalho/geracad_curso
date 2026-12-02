# -*- coding: utf-8 -*-

from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import FeriadoCommon

REF = date(2027, 12, 8)  # quarta; semana 06/12 (seg) .. 12/12 (dom)


@tagged('post_install', '-at_install')
class TestHorarioSemana(FeriadoCommon):

    def _linha(self, dia, horario=None, inicio=19.0, fim=20.0):
        return self.env['geracad.curso.turma.horario.linha'].create({
            'horario_id': (horario or self.horario).id,
            'disciplina_id': self.disciplina.id,
            'professor_id': self.professor.id,
            'sala_id': self.sala.id,
            'dia_semana': dia,
            'hora_inicio': inicio,
            'hora_termino': fim,
        })

    def _feriado(self, name, inicio, fim=False):
        return self.env['geracad.curso.feriado'].create({
            'name': name,
            'data_inicio': inicio,
            'data_fim': fim,
            'company_id': self.company.id,
        })

    def _estado(self, dia):
        semana = self.horario._estado_semana(REF)
        return [d for d in semana if d['dia'] == dia][0]

    def test_dia_vazio_nao_marcado_a_definir(self):
        self._linha('0')
        self.assertEqual(self._estado('2')['estado'], 'a_definir')
        aviso = self.horario.aviso_dias_indefinidos
        self.assertIn('Quarta-feira sem aulas e sem marcação de folga', aviso)
        self.assertNotIn('Segunda-feira', aviso)
        self.assertNotIn('Sábado', aviso)
        self.assertNotIn('Domingo', aviso)

    def test_sem_aula_marcado(self):
        self._linha('0')
        self.horario.sem_aula_quarta = True
        self.assertEqual(self._estado('2')['estado'], 'sem_aula')
        self.assertNotIn('Quarta-feira', self.horario.aviso_dias_indefinidos or '')

    def test_bloqueia_marcar_dia_com_aula(self):
        self._linha('4')
        with self.assertRaises(ValidationError):
            self.horario.write({'sem_aula_sexta': True})

    def test_bloqueia_marcar_dia_com_aula_via_campo_do_dia(self):
        # a form edita pelas O2m por dia, nao por todos_horarios_ids
        self.horario.write({'sexta_horarios_ids': [(0, 0, {
            'disciplina_id': self.disciplina.id,
            'professor_id': self.professor.id,
            'sala_id': self.sala.id,
            'dia_semana': '4',
            'hora_inicio': 19.0,
            'hora_termino': 20.0,
        })]})
        with self.assertRaises(ValidationError):
            self.horario.write({'sem_aula_sexta': True})

    def test_bloqueia_linha_em_dia_marcado(self):
        self.horario.sem_aula_quarta = True
        with self.assertRaises(ValidationError):
            self._linha('2')

    def test_bloqueia_linha_em_dia_marcado_via_campo_do_dia(self):
        self.horario.sem_aula_quarta = True
        with self.assertRaises(ValidationError):
            self.horario.write({'quarta_horarios_ids': [(0, 0, {
                'disciplina_id': self.disciplina.id,
                'professor_id': self.professor.id,
                'sala_id': self.sala.id,
                'dia_semana': '2',
                'hora_inicio': 19.0,
                'hora_termino': 20.0,
            })]})

    def test_bloqueia_marcar_e_cadastrar_no_mesmo_write(self):
        with self.assertRaises(ValidationError):
            self.horario.write({
                'sem_aula_quarta': True,
                'quarta_horarios_ids': [(0, 0, {
                    'disciplina_id': self.disciplina.id,
                    'professor_id': self.professor.id,
                    'sala_id': self.sala.id,
                    'dia_semana': '2',
                    'hora_inicio': 19.0,
                    'hora_termino': 20.0,
                })],
            })

    def test_bloqueia_mover_linha_para_dia_marcado(self):
        linha = self._linha('1')
        self.horario.sem_aula_quarta = True
        with self.assertRaises(ValidationError):
            linha.write({'dia_semana': '2'})

    def test_feriado_esconde_aula(self):
        self._linha('2')
        self._feriado('Feriado Teste', date(2027, 12, 8))
        dia = self._estado('2')
        self.assertEqual(dia['estado'], 'feriado')
        self.assertEqual(dia['feriado'].name, 'Feriado Teste')

    def test_recesso_cruzando_semana(self):
        self._feriado('Recesso Teste', date(2027, 12, 1), date(2027, 12, 7))
        self.assertEqual(self._estado('0')['estado'], 'feriado')
        self.assertEqual(self._estado('1')['estado'], 'feriado')
        self.assertNotEqual(self._estado('2')['estado'], 'feriado')

    def test_fim_de_semana(self):
        self._linha('0')
        semana = self.horario._estado_semana(REF)
        self.assertEqual(len(semana), 5)
        self.assertEqual([d['dia'] for d in semana], ['0', '1', '2', '3', '4'])
        self.assertEqual(semana[0]['data'], date(2027, 12, 6))
        self.assertEqual(semana[0]['nome'], 'Segunda-feira')

        self._linha('5')
        semana = self.horario._estado_semana(REF)
        self.assertEqual(len(semana), 6)
        sabado = semana[-1]
        self.assertEqual(sabado['dia'], '5')
        self.assertEqual(sabado['estado'], 'aula')
        self.assertEqual(sabado['data'], date(2027, 12, 11))
        self.assertEqual(len(sabado['linhas']), 1)

    def test_linhas_ordenadas_por_hora(self):
        self._linha('0', inicio=21.0, fim=22.0)
        self._linha('0', inicio=19.0, fim=20.0)
        linhas = self._estado('0')['linhas']
        self.assertEqual(linhas.mapped('hora_inicio'), [19.0, 21.0])

    def test_feriado_de_turma_tem_precedencia_sobre_outra_turma(self):
        self.env['geracad.curso.feriado'].create({
            'name': 'So da outra turma',
            'data_inicio': date(2027, 12, 8),
            'company_id': self.company.id,
            'curso_turma_id': self.outra_turma.id,
        })
        self.assertNotEqual(self._estado('2')['estado'], 'feriado')

    def test_feriado_usa_company_da_turma_e_nao_do_horario(self):
        self.horario.company_id = self.outra_company
        self._feriado('Feriado da unidade da turma', date(2027, 12, 8))
        self.env['geracad.curso.feriado'].create({
            'name': 'Feriado da unidade do horario',
            'data_inicio': date(2027, 12, 9),
            'company_id': self.outra_company.id,
        })
        self.assertEqual(self._estado('2')['estado'], 'feriado')
        self.assertNotEqual(self._estado('3')['estado'], 'feriado')
