# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta

import logging

_logger = logging.getLogger(__name__)

SEM_AULA_FIELDS = {
    '0': 'sem_aula_segunda',
    '1': 'sem_aula_terca',
    '2': 'sem_aula_quarta',
    '3': 'sem_aula_quinta',
    '4': 'sem_aula_sexta',
    '5': 'sem_aula_sabado',
    '6': 'sem_aula_domingo',
}

DIAS_SEMANA = [
    ('0', 'Segunda-feira'),
    ('1', 'Terça-feira'),
    ('2', 'Quarta-feira'),
    ('3', 'Quinta-feira'),
    ('4', 'Sexta-feira'),
    ('5', 'Sábado'),
    ('6', 'Domingo'),
]

# campo One2many (com domain por dia) usado pela form de cada dia
DIA_LINHAS_FIELDS = {
    '0': 'segunda_horarios_ids',
    '1': 'terca_horarios_ids',
    '2': 'quarta_horarios_ids',
    '3': 'quinta_horarios_ids',
    '4': 'sexta_horarios_ids',
    '5': 'sabado_horarios_ids',
    '6': 'domingo_horarios_ids',
}


class GeracadCursoTurmaHorario(models.Model):
    """
    Modelo para armazenar os horários das turmas de disciplinas dos cursos.
    Permite definir em quais dias da semana e horários específicos cada disciplina é ministrada.
    """
    _name = "geracad.curso.turma.horario"
    _description = "Horários das Turmas de Disciplinas"
    _check_company_auto = True
    

    # Herança de funcionalidades de rastreamento de mensagens
    _inherit = ['mail.thread']

    # Campos básicos
    name = fields.Char(
        string="Código do Horário",
       
    )

    @api.model
    def create(self, vals):
        
        now = datetime.now()
        ano_mes = f"{now.year}{now.month:02d}"
       
        
        curso_turma = self.env['geracad.curso.turma'].search([('id', '=', self.env.context.get('default_curso_turma_id') )],limit=1)
        if curso_turma:
            _logger.info("curso turma encontrado")
            vals['name'] = f"{curso_turma.name}/{ano_mes}"
        else:
            _logger.info("curso turma não encontrado")
            vals['name'] = f"{ano_mes}"
       

        result = super(GeracadCursoTurmaHorario, self).create(vals)

        return result
    
  
            
   
    company_id = fields.Many2one(
        'res.company',
        string="Unidade",
        required=True,
        default=lambda self: self.env.company
    )

    # Relacionamento com a turma do curso (relacionado através da turma de disciplina)
    curso_turma_id = fields.Many2one(
        'geracad.curso.turma',
        string='Turma do Curso',
      
    )

    # Relacionamento com o curso (relacionado através da turma)
    curso_id = fields.Many2one(
        'geracad.curso',
        string='Curso',
        related='curso_turma_id.curso_id',
        readonly=True,
        store=True
    )
    todos_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        string='Todos os Horários'
    )

    segunda_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '0')],
        string='Horários - Segunda'
    )

    terca_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '1')],
        string='Horários - Terça'
    )

    quarta_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '2')],
        string='Horários - Quarta'
    )

    quinta_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '3')],
        string='Horários - Quinta'
    )

    sexta_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '4')],
        string='Horários - Sexta'
    )

    sabado_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '5')],
        string='Horários - Sábado'
    )

    domingo_horarios_ids = fields.One2many(
        'geracad.curso.turma.horario.linha',
        'horario_id',
        domain=[('dia_semana', '=', '6')],
        string='Horários - Domingo'
    )

    # Campo para ativar/desativar o horário
    active = fields.Boolean(
        string='Ativo',
        default=True,
        tracking=True,
        help="Marque para desativar este horário"
    )

    # Campo para observações/notas sobre o horário
    observacoes = fields.Text(
        string='Observações',
        help="Observações adicionais sobre este horário"
    )

    # Dias da semana marcados explicitamente como sem aula
    sem_aula_segunda = fields.Boolean(string='Segunda-feira', tracking=True)
    sem_aula_terca = fields.Boolean(string='Terça-feira', tracking=True)
    sem_aula_quarta = fields.Boolean(string='Quarta-feira', tracking=True)
    sem_aula_quinta = fields.Boolean(string='Quinta-feira', tracking=True)
    sem_aula_sexta = fields.Boolean(string='Sexta-feira', tracking=True)
    sem_aula_sabado = fields.Boolean(string='Sábado', tracking=True)
    sem_aula_domingo = fields.Boolean(string='Domingo', tracking=True)

    aviso_dias_indefinidos = fields.Char(
        string='Aviso de dias indefinidos',
        compute='_compute_aviso_dias_indefinidos')

    @api.depends(*(list(SEM_AULA_FIELDS.values())
                   + [DIA_LINHAS_FIELDS[d] for d in ('0', '1', '2', '3', '4')]))
    def _compute_aviso_dias_indefinidos(self):
        nomes = dict(DIAS_SEMANA)
        for rec in self:
            avisos = []
            for dia in ('0', '1', '2', '3', '4'):  # so segunda a sexta
                if rec[SEM_AULA_FIELDS[dia]] or rec[DIA_LINHAS_FIELDS[dia]]:
                    continue
                avisos.append(_("%s sem aulas e sem marcação de folga") % nomes[dia])
            rec.aviso_dias_indefinidos = "; ".join(avisos) if avisos else False

    @api.constrains(*(list(SEM_AULA_FIELDS.values())
                      + ['todos_horarios_ids']
                      + list(DIA_LINHAS_FIELDS.values())))
    def _check_sem_aula_sem_linhas(self):
        nomes = dict(DIAS_SEMANA)
        Linha = self.env['geracad.curso.turma.horario.linha']
        for rec in self:
            marcados = [d for d, f in SEM_AULA_FIELDS.items() if rec[f]]
            if not marcados:
                continue
            com_aula = Linha.sudo().search([
                ('horario_id', '=', rec.id),
                ('dia_semana', 'in', marcados),
            ], limit=1)
            if com_aula:
                raise ValidationError(_(
                    "%s tem aulas cadastradas; não pode ser marcado como sem aula."
                ) % nomes[com_aula.dia_semana])

    def _estado_semana(self, data_ref):
        """
        Estado de cada dia da semana (segunda a domingo) que contém data_ref.
        Prioridade: feriado > aula > sem_aula > a_definir.
        Sábado e domingo só entram se tiverem linhas de aula.
        """
        self.ensure_one()
        segunda = data_ref - timedelta(days=data_ref.weekday())
        domingo = segunda + timedelta(days=6)
        company = self.curso_turma_id.company_id or self.company_id
        feriados = self.env['geracad.curso.feriado']._feriados_no_periodo(
            company, self.curso_turma_id, segunda, domingo)
        resultado = []
        for dia, nome in DIAS_SEMANA:
            linhas = self.todos_horarios_ids.filtered(
                lambda l: l.dia_semana == dia).sorted('hora_inicio')
            if dia in ('5', '6') and not linhas:
                continue
            data = segunda + timedelta(days=int(dia))
            feriado = feriados.get(data) or False
            if feriado:
                estado = 'feriado'
            elif linhas:
                estado = 'aula'
            elif self[SEM_AULA_FIELDS[dia]]:
                estado = 'sem_aula'
            else:
                estado = 'a_definir'
            resultado.append({
                'dia': dia,
                'nome': nome,
                'data': data,
                'estado': estado,
                'feriado': feriado,
                'linhas': linhas,
            })
        return resultado

    

   

    def _get_dia_semana_display(self):
        """
        Retorna o nome do dia da semana formatado
        """
        return dict(self._fields['dia_semana'].selection)[self.dia_semana] if self.dia_semana else ''

    def _get_hora_formatada(self, hora_float):
        """
        Converte hora em formato float para string formatada (HH:MM)
        """
        if hora_float is not False:
            hora_int = int(hora_float)
            minuto_int = int((hora_float - hora_int) * 60)
            return f"{hora_int:02d}:{minuto_int:02d}"
        return ""

    # @api.model
    # def name_get(self):
    #     """
    #     Personaliza a exibição do nome do registro
    #     """
    #     result = []
    #     for record in self:
    #         if record.disciplina_id and record.dia_semana:
    #             dia_nome = record._get_dia_semana_display()
    #             hora_inicio = record._get_hora_formatada(record.hora_inicio)
    #             name = f"[{record.disciplina_id.name}] {dia_nome} {hora_inicio}"
    #         else:
    #             name = record.name or "Novo Horário"
    #         result.append((record.id, name))
    #     return result


class GeracadCursoTurmaHorarioLinha(models.Model):
    _name = "geracad.curso.turma.horario.linha"
    _description = "Linhas dos Horários das Turmas de Disciplinas"
    _check_company_auto = True
    _order = "disciplina_id, dia_semana, hora_inicio"

    _inherit = ['mail.thread']
    
    horario_id = fields.Many2one(
        'geracad.curso.turma.horario',
        string='Horário',
        required=True,
        ondelete='cascade'
    )
    
    disciplina_id = fields.Many2one(
        'geracad.curso.disciplina',
        string='Disciplina',
        required=True,
        ondelete='cascade'
    )
    
    dia_semana = fields.Selection([
        ('0', 'Segunda-feira'),
        ('1', 'Terça-feira'),
        ('2', 'Quarta-feira'),
        ('3', 'Quinta-feira'),
        ('4', 'Sexta-feira'),
        ('5', 'Sábado'),
        ('6', 'Domingo')
    ], string='Dia da Semana', required=True)
    
    professor_id = fields.Many2one(
        'res.partner',
        domain=[('e_professor','=', True)],
        string="Professor",
        required=True
    )
    sala_id = fields.Many2one(
        'geracad.curso.sala',
        string="Sala",
        required=True
    )
    
    
    hora_inicio = fields.Float(
        string='Hora de Início',
        required=True,
        help="Hora de início no formato decimal (ex: 19.0 para 19:00, 19.5 para 19:30)"
    )
    
    hora_termino = fields.Float(
        string='Hora de Término',
        required=True,
        help="Hora de término no formato decimal (ex: 22.0 para 22:00, 22.5 para 22:30)"
    )
    
    @api.onchange('hora_inicio', 'hora_termino')
    def _onchange_horarios(self):
        """
        Validação no lado do cliente: alerta quando horário de término é menor ou igual ao de início
        """
        if self.hora_inicio and self.hora_termino:
            if self.hora_termino <= self.hora_inicio:
                # Formata as horas para exibição
                hora_inicio_str = '%02d:%02d' % (int(self.hora_inicio), int((self.hora_inicio % 1) * 60))
                hora_termino_str = '%02d:%02d' % (int(self.hora_termino), int((self.hora_termino % 1) * 60))
                
                return {
                    'warning': {
                        'title': _('Atenção: Horário Inválido!'),
                        'message': _(
                            'O horário de término (%s) deve ser posterior ao horário de início (%s).\n\n'
                            'Por favor, corrija os horários antes de salvar.'
                        ) % (hora_termino_str, hora_inicio_str)
                    }
                }
  
    @api.constrains('dia_semana', 'horario_id')
    def _check_dia_sem_aula(self):
        """Bloqueia aulas em dia marcado como sem aula no horário."""
        nomes = dict(DIAS_SEMANA)
        for rec in self:
            campo = SEM_AULA_FIELDS.get(rec.dia_semana)
            if campo and rec.horario_id and rec.horario_id[campo]:
                raise ValidationError(_(
                    "%s está marcado como sem aula; desmarque antes de cadastrar aulas nesse dia."
                ) % nomes[rec.dia_semana])

    @api.constrains('hora_inicio', 'hora_termino')
    def _check_horarios(self):
        """
        Valida se o horário de término é posterior ao horário de início
        """
        for record in self:
            try:
                if record.hora_termino <= record.hora_inicio:
                    raise ValidationError(_("O horário de término deve ser posterior ao horário de início."))
            except Exception as e:
                _logger.error("Erro na validação de horários: %s", str(e))
                raise ValidationError(_("Erro ao validar horários: %s") % str(e))

    @api.constrains('disciplina_id', 'dia_semana', 'hora_inicio', 'hora_termino', 'horario_id')
    def _check_conflito_horario(self):
        """
        Verifica se não há conflito de horários para a mesma turma/disciplina no mesmo horário
        """
        for record in self:
            try:
                # Só verifica se está ativo
                if not hasattr(record, 'active') or not record.active:
                    continue
                    
                # Verifica se tem o horario_id (registro pai)
                if not record.horario_id:
                    continue
                
                # Busca outros horários ativos para o mesmo horario_id (mesmo período/turma)
                # que tenham conflito de professor, sala ou disciplina no mesmo dia/horário
                conflitos = self.search([
                    ('id', '!=', record.id),
                    ('horario_id', '=', record.horario_id.id),
                    ('dia_semana', '=', record.dia_semana),
                    ('active', '=', True),
                    '|',
                    # Conflito: novo horário inicia dentro de um horário existente
                    '&', ('hora_inicio', '<=', record.hora_inicio), ('hora_termino', '>', record.hora_inicio),
                    # Conflito: novo horário termina dentro de um horário existente
                    '&', ('hora_inicio', '<', record.hora_termino), ('hora_termino', '>=', record.hora_termino)
                ])
                
                if conflitos:
                    # Verifica conflitos específicos
                    mensagens = []
                    for conflito in conflitos:
                        if conflito.disciplina_id == record.disciplina_id:
                            mensagens.append(_("A disciplina '%s' já está agendada neste horário.") % record.disciplina_id.name)
                        if conflito.professor_id == record.professor_id:
                            mensagens.append(_("O professor '%s' já está alocado neste horário.") % record.professor_id.name)
                        if conflito.sala_id == record.sala_id:
                            mensagens.append(_("A sala '%s' já está ocupada neste horário.") % record.sala_id.name)
                    
                    if mensagens:
                        raise ValidationError("\n".join(set(mensagens)))
                        
            except ValidationError:
                # Re-raise ValidationError para que seja exibido ao usuário
                raise
            except Exception as e:
                # Captura outros erros e loga
                _logger.error("Erro na validação de conflito de horários: %s", str(e))
                raise ValidationError(_("Erro ao validar conflito de horários: %s") % str(e))