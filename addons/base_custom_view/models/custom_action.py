# python
import xml.etree.ElementTree as ET
import logging

# odoo
from odoo import fields, models, api


class CustomAction(models.Model):
	_name = 'base.custom.action'
	_description = "Base Custom Action"
	_order = 'sequence asc'
			
	# fields
	sequence = fields.Integer(string="Sequence", default=0)
	name = fields.Char(string="Name", default='', translate=True)
	show_name = fields.Boolean(string="Name visible", default=True)
	menu_id = fields.Many2one('base.custom.menu', string="Menu")
	icon = fields.Char(string="Icon")
	show_icon = fields.Boolean(string="Icon visible", default=True)
	role_icon = fields.Selection([('hidden', 'Hidden'), ('icon', 'Icon'), ('img', 'Image')], compute='_compute_role_icon')
	type = fields.Selection([('action', 'Action'), ('object', 'Object'), ('js', 'Javascript'), ('info', 'Informative')], string="Type", default='action')
	call = fields.Char(string="Action Call", help="A xml_id of action, method custom menu, method custom action or javascript method")
	classes = fields.Char(string="Button classes", default='bg-white')
	width = fields.Char(string="Container classes", default='w25')
	groups = fields.Char(string="Groups")
	visible = fields.Boolean(string="Visible", compute='_compute_visible')
	active = fields.Boolean(string="Active", default=True)

	# computes
	@api.depends('groups')
	def _compute_visible(self):
		''' Compute when a action is visible base in his groups
		'''
		session_user = self.env.user
		for action in self:
			visible = True
			if action.groups:
				visible = any([session_user.has_group(group) for group in action.groups.split(',')])
			action.visible = visible

	@api.depends('icon')
	def _compute_role_icon(self):
		''' Compute the role icon field to determinate if is a icon, info or image
			to show into action.
		'''
		for action in self:
			if not action.icon:
				action.role_icon = 'hidden'
				continue

			role = 'icon'
			if action.icon and action.icon[0] == '/':
				role = 'img'
			action.role_icon = role

	# actions
	def parse(self, action_id, force=False):
		''' Parse the action as a html content data, this
			result is visible into the kanban.

			Parameters
			-------------
			action_id: Int, Id of action to work
			force    : Bool, if ignore visibility or not

			Returns
			------------
			Content html: str
		'''
		action = self.browse([action_id])
		if not force and not action.visible:
			return ''

		if action.type == 'info':
			return action.render_as_info()
		return action.render_as_button()

	def render_as_button(self, tostring=True):
		''' Render this action as a button default element style

			Parameters
			-------------
			tostring : Bool, if you want return a string or ET object

			Returns
			------------
			Content html: <str> if tostring is true
			Content     : <ET object> if tostring is false
		'''
		div = ET.fromstring('<div></div>')
		div.set('class', f'kanban-button-container text-center {self.width}')
		button = self.render_button(self.read()[0], False)
		div.append(button)
		
		if self.show_name:
			text = ET.fromstring(f'<p>{self.name}</p>')
			div.append(text)

		return ET.tostring(div, encoding='utf-8') if tostring else div
	
	def render_as_info(self, tostring=True):
		''' Render this action as a text info calculated base in call field.

			Parameters
			-------------
			tostring : Bool, if you want return a string or ET object

			Returns
			------------
			Content html: <str> if tostring is true
			Content     : <ET object> if tostring is false
		'''
		div = ET.fromstring('<div></div>')
		if self.classes.find('with-button') >= 0:
			div.set('class', f'kanban-button-container text-center {self.width}')
		else:
			div.set('class', f'custom_kanban_info {self.classes} {self.width}')

		div.append(
			ET.fromstring( eval(f'self.{self.call}')() )
		)
		return ET.tostring(div, encoding='utf-8')
	
	def render_button(self, props={}, tostring=True):
		''' Render a button based into "props" dict, this is a object with
			the fields of a action, but no a instance in runtime.

			Parameters
			-------------
			props    : Dict, fields dict props of a action to render
			tostring : Bool, if you want return a string or ET object

			Returns
			------------
			Content html: <str> if tostring is true
			Content     : <ET object> if tostring is false
		'''
		button = ET.fromstring("<button></button>")
		button.set('class', f'btn oe_kanban_action oe_kanban_action_button {props["classes"]}')
		button.set('data-type', props['type'])
		button.set('data-name', props['call'])
		if props['role_icon'] == 'icon':
			icon = ET.fromstring('<i></i>')
			icon.set('class', f'fa fa-{props["icon"]}')
			button.append(icon)
		elif props['role_icon'] == 'img':
			img = ET.fromstring('<img/>')
			img.set('src', props['icon'])
			img.set('width', '50px')
			button.append(img)
		return ET.tostring(button, encoding='utf-8') if tostring else button
