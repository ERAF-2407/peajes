# -*- coding:utf-8 -*-
# modulos importados de python
from datetime import datetime

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.vehicle_toll_admin.scripts import utils


class Channel(models.Model):
    _name = "vta.channel"
    _inherit = ['mail.thread']
    _rec_name = "display_name"
    _description = "Channel management data."
     
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def write(self, values):
        '''
            @override: Despues de actualizar el registro se evalua algun cambio de estatus o estado
            para generar el hilo del mail.thread en el formulario.
        '''
        res = super(Channel, self).write(values)
        if 'status' in values:
            self.message_post(body="Status changed: %s" % values['status'], partner_ids=[self.env.user.partner_id.id])
        if 'state' in values:
            self.message_post(body="State changed: %s" % values['state'], partner_ids=[self.env.user.partner_id.id])
        return res

    @api.model
    def create(self, values):
        '''
            @override: Si no hay un token al momento de crear el registro de genera.
        '''
        if not values.get('token'):
            values['token'] = utils.default_hash()  
        return super(Channel, self).create(values)

    def read(self, fields=None, load='_classic_read'):
        '''
            @override: Al momento de la lectura de informacion permite
            anexar la informacion del team_member_id.
        '''
        res = super().read(fields=fields, load=load)

        if 'team_member_id' in fields:
            # Si se agrega team_member_id en el llamado se muestra el nombre completo
            team_member_ids = [r['team_member_id'][0] for r in res if r['team_member_id']]
            users = self.env['res.users'].search([('id', 'in', team_member_ids)])
            for user in users:
                for i, r in enumerate(res):
                    if r['team_member_id'][0] == user.id:
                        res[i]['team_member_id'] = [user.id, user._get_full_name()]
                        break
        return res
       
    #-------------- Onchanges ----------------

    #-------------- Actions -----------
    def action_detector(self):
        '''
            Retorna una configuracion de accion de ventana con los ids de los detectores asociados.
            @return {dict} act.window config
        '''
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'vta.detector',
            'name': 'Detector',             
            'view_mode': 'tree',
            'target': 'current',
            'domain': [("id", "in", self.browse(self.id).detector_ids.ids)],
            'view_id': self.env.ref('vehicle_toll_admin.vta_detector_tree_view').id,
        }

    #-------------- Metodos auxiliares Varios ---------
    def filtered_move_by_date(self, start, end):
        '''
            Aplicar filtro de movimientos a partir de una fecha de inicio y fin
            @param {string} date
            @param {string} end
            @return {vta.channel.movement} movimientos filtrados.
        '''
        movements =  self.movement_ids
        if start:
            movements = movements.filtered(lambda movement: str(movement.create_date) >= start)
        if end:
            movements = movements.filtered(lambda movement: str(movement.create_date) <= end)
        return movements

    def action_button_draft(self):
        '''
            Pasar a borrador el state del canal
        '''
        self.write({
            'state': 'draft'
        })

    def action_button_completed(self):
        '''
            Pasar a completado el state del canal, para ello debe contar con al menos un detector de cada
            tipo.
        '''
        if len(self.detector_ids) == 0:
            raise Warning(_('Must have at least and associated detector'))

        types = self.env['vta.detector']._SELECTION
        for t in types:
            exist = False
            for d in self.detector_ids:
                if d.type_device == t[0]:
                    exist = True
                    break
            if not exist:
                raise Warning(_('Does not contain type device %s') % (t[1]) )
        else:      
            self.write({
                'state': 'completed'
            })
    
    def action_button_validated(self):
        '''
            Pasar el state del canal a validado.
        '''
        self.write({
            'state': 'validated'
        })

    def action_button_open(self):
        '''
            Pasar el state del canal a abierto.
        '''
        self.write({
            'status':'open' 
        })
        self.post_movement()

    def action_button_closed(self):
        '''
            Pasar el state del canal a cerrado.
        '''
        self.write({
            'status': 'close'
        })
        self.post_movement()

    def post_movement(self):
        self.env['vta.channel.movement'].create({
            'channel_id': self.id,
            'user_id': self.team_member_id.id,
            'status': self.status,
            'reason': self._context.get('wizard_reason'),
        })

    #-------------- Métodos default para campos ----------
    @api.onchange('team_id')
    def _onchange_domain_user_id(self):
        '''
            Aplicar un domain sobre los miembros del equipo seleccionado (team_member_id) al
            generar un cambio en el equipo asociado al canal.
            @return {dict}
        '''
        if self.team_id:
            return {
                'domain': {
                    'team_member_id': [('id', 'in', self.team_id.member_ids.ids)]
                }
            }

    @api.depends('channel', 'channel_address')
    def compute_display_name(self):
        '''
            Computar el display_name del canal en funcion de la direccion del canal y el numero.
        '''
        for record in self:
            if record.channel and record.channel_address:
                record.display_name = record.channel_address + " ( #" + str(record.channel) +" )"
    
    @api.depends('detector_ids')
    def compute_num_detectors(self):
        '''
            Computar el numero de detectores asociados al canal.
        '''
        for record in self:
            if record.detector_ids:
                record.num_detectors = len(record.detector_ids)
            else:
                record.num_detectors = 0
                
    def _compute_default_token(self):
        '''
            Computar un token unico por registro del canal.
        '''
        for record in self:
            record.token = utils.default_hash()
            
    def _compute_readonly_detectors(self):
        user = self.env.user
        for record in self:
            record.readonly_detectors = record.state != 'draft' or not user.has_group('base.group_system')
            
    #-------------- Definición de columnas ----------
    display_name = fields.Char(
        string='Name',
        readonly=True,
        compute=compute_display_name,
        store=True,
        help='Display name of this record.'
    )

    channel = fields.Char(
        string="Channel",
        required=False,
        help='Number of the channel.'
    )

    channel_address = fields.Char(
        string="Channel Address",
        required=False,
        default='',
        help='Channel direction',
    )

    company_id = fields.Many2one(
        'res.company',
        string="Company",
        default=lambda self: self.env.user.company_id.id,
        readonly=True,
        required=True,
        help='Associated company of this channel.'
    )

    detector_ids = fields.Many2many(
        "vta.detector",
        required=True,
        help='Associateds detectors with this channel.'
    )

    num_detectors = fields.Char(
        store=False,
        compute=compute_num_detectors,
        help='Computed number of the detectors.'
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('completed', 'Completed'),
        ('validated', 'Validated')
    ],  default='draft',
        string = 'State',
        help='Current state of channel',
    )

    status = fields.Selection([
        ('open' ,'Open'),
        ('close' , 'Close')], 
        default='close',
        string = 'Status',
        help='Current status of channel',
    )

    team_id = fields.Many2one(
        comodel_name='vta.team',
        string='Asigned Team',
        help='Equipo de personal asignado.'
    )

    user_id = fields.Many2one(
        related='team_id.user_id',
    )

    team_member_id = fields.Many2one(
        comodel_name='res.users',
        help='Team member asociated with this channel.',
    )
    team_member_ids = fields.Many2many(related="team_id.member_ids")

    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
        help='Unique token of this register.'
    )

    movement_ids = fields.One2many(
        comodel_name='vta.channel.movement', 
        inverse_name='channel_id', 
        string='Movements',
        help='Movements history of this channel.',
    )
    
    readonly_detectors = fields.Boolean(compute='_compute_readonly_detectors', string="Detectores")

    #-------------- Constrains --------------
    # @api.constrains('channel')
    # def limit_channel_number(self):
    #     if self.channel <= 0:
    #         raise UserError(_("Must be greater than zero!"))
    #     elif len(str(self.channel)) > 2:
    #         raise UserError(_("It cannot have more than two digits!"))
