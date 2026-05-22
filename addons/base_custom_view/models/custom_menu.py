# python
import logging
import re

# odoo
from odoo import fields, models, api, _
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)

class CustomMenu(models.Model):
	_name = 'base.custom.menu'
	_description = "Base Custom Menu"
	_order = 'sequence asc'

	# fields
	name = fields.Char(string="Name", translate=True)
	sequence = fields.Integer(string="Sequence", default=0)
	background_type = fields.Selection([('color', 'Color'), ('image', 'Image')], string="Background type", default=False)
	background_image = fields.Binary(string="Background Image", default=False)
	background_icon = fields.Char(string="Icon")
	card_class = fields.Char(string="Card Color", default='', help="A background class of boostrap or custom")
	action_ids = fields.One2many('base.custom.action', 'menu_id', string="Actions")
	groups = fields.Char(string="Groups", default='')
	visible = fields.Boolean(string="Visible", compute='_compute_visible')
	active = fields.Boolean(string="Active", default=True)


	# computes
	@api.depends('groups')
	def _compute_visible(self):
		''' Compute when a menu is visible or not base his groups and actions.visible
			elements.
		'''
		session_user = self.env.user
		for menu in self:
			visible = any(menu.action_ids.mapped('visible'))			
			if visible and menu.groups:
				visible = any([session_user.has_group(group) for group in menu.groups.split(',')])
			menu.visible = visible

	# actions	
	def custom_action_read(self, action_ids):		
		''' Read the custom action to return this data in a kanban view
			using the action menu parser.

			Parameters
			-------------
			action_ids: <List> ids of actions to read

			Returns
			------------
			List of actions: <List<Dict>> with id, parsed elements
		'''
		CustomActions = self.env['base.custom.action']
		actions = []
		for action_id in action_ids:
			actions.append({
				'id': action_id,
				'parsed': CustomActions.parse(action_id),
			})
		return actions
	
	def read(self, fields=None, load='_classic_read'):
		''' Overrided to read the needly actions parameters to
			return into kanban view.
		'''
		res = super().read(fields=fields, load=load)
		for r in res:
			r['action_ids'] = self.custom_action_read(r['action_ids'])
		return res
	
	# action
	def action_custom_call(self):
		# TODO: Implementar bien
		raise AccessError(_('Not implemented action custom call'))

	def _id_or_xml_id(self, identifier, return_int=True):
		''' Identifie is the "identifier" parameter is a string or integer,
		    when this is a Integer only return, else the identifiers is
		    taked as xml data record, search and return the id of this.

			Parameters
			-------------
			identifier : <Str|Int> id or xml_id of a record
			return_int : Bool, if you want return only the id or a record

			Returns
			------------
			id or record of identifier: <Int|Mixed>
		'''
		if isinstance(identifier, str):
			record = self.env.ref(identifier)
			return record.id if return_int else record
		return identifier

	def action_read(self, xml_id):
		''' Return a action with the primary props to show a basic action

			Parameters
			-------------
			xml_id: <Str> a xml identifier of a record data action

			Returns
			------------
			Dict action parameters
		'''
		action = self.env.ref(xml_id)
		params = {
			'type': action.type,
			'res_model': action.res_model,
			'name': action.name,
			'context': action.context,
			'view_mode': action.view_mode,
			'views': action.views,
		}
		if action.limit:
			params['limit'] = action.limit
		return params

	def action_form(self, xml_id, form_id, res_id=None):
		''' Return a action with the primary props to show a basic action and transform
			this is a form view with record.

			Parameters
			-------------
			xml_id: <Str> a xml identifier of a record data action
			form_id: <Str> a xml identifier of a record data form view
			res_id: <Int> a xml identifier o int of record to set by default into form

			Returns
			------------
			Dict action parameters
		'''
		action = self.action_read(xml_id)
		action['view_mode'] = 'form'
		action['views'] = [(self._id_or_xml_id(form_id), 'form')]
		action['res_id'] = self._id_or_xml_id(res_id)
		return action
