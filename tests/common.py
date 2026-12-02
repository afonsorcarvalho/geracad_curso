# -*- coding: utf-8 -*-

from odoo.tests.common import SavepointCase


class FeriadoCommon(SavepointCase):
    """Fixtures compartilhadas pelos testes de feriados / folgas / horário."""

    @classmethod
    def setUpClass(cls):
        super(FeriadoCommon, cls).setUpClass()
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'Unidade Teste Feriado A', 'sigla': 'UTA'})
        cls.outra_company = Company.create({'name': 'Unidade Teste Feriado B', 'sigla': 'UTB'})

        tipo = cls.env['geracad.curso.type'].create({'name': 'Tipo Teste Feriado'})
        curso = cls.env['geracad.curso'].create({
            'name': 'Curso Teste Feriado',
            'sigla': 'CTF',
            'type_curso': tipo.id,
            'company_id': cls.company.id,
        })
        Turma = cls.env['geracad.curso.turma']
        cls.turma = Turma.create({
            'curso_id': curso.id,
            'company_id': cls.company.id,
            'turno': 'NOT',
        })
        cls.outra_turma = Turma.create({
            'curso_id': curso.id,
            'company_id': cls.company.id,
            'turno': 'MAT',
        })
        cls.horario = cls.env['geracad.curso.turma.horario'].create({
            'curso_turma_id': cls.turma.id,
            'company_id': cls.company.id,
        })
        cls.disciplina = cls.env['geracad.curso.disciplina'].create({
            'name': 'Disciplina Teste Feriado',
        })
        cls.professor = cls.env['res.partner'].create({
            'name': 'Professor Teste Feriado',
            'e_professor': True,
        })
        cls.sala = cls.env['geracad.curso.sala'].create({
            'name': 'Sala Teste Feriado',
        })
