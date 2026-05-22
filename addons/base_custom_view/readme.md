# Base Custom View

### Éste módulo te permite crear elementos de menú en forma de visualización de vista "Kanban" como registros customizables en el nuevo modelo de Custom Menu.

## Customizacion inicial tras heredar el modulo

### En esencia el modulo cuenta con registro predefino al cual solo necesitas cambiarle su nombre al nombre que prefieras para tu categoria, ejemplo:

### 1.- Defina el menu de tu aplicacion:
>
	<menuitem name="MY APP" id="my_app_custom_root" action="base_custom_view.base_custom_menu_action" sequence="0" />

### 2.- Redefina la accion del modulo base (opcional)
>
    <record model="ir.actions.act_window" id="base_custom_view.base_custom_menu_action">
        <field name="name">MY APP</field>
    </record>

## Agregar nuevo registro kanban

### Para ello define un nuevo registro apuntando al modelo base.custom.menu en el cual agregues los parametros necesarios para tu menu, ejemplo:
>
    <record id="my_app_custom" model="base.custom.menu">
        <field name="name">My app primary category</field>
        <field name="sequence" eval="1" />
        <field name="background_type">color</field>
        <field name="card_class">bg-gradient-green</field>
        <field name="background_icon">tablet</field>
    </record>

## Agregar una nueva accion

### Cada accion se representa en el menu indicado en el parametro "menu_id" al definir dicha accion.

>
    <record id="my_app_action_settings" model="base.custom.action">
        <field name="name">Settings</field>
        <field name="menu_id" ref="my_app_custom" />
        <field name="icon">cog</field>
        <field name="type">action</field>
        <field name="call">my_app.my_action_window_setting</field>
        <field name="sequence" eval="1" />
    </record>

### Existen 4 posibles tipo de accion para el atributo "type" acompañados del atributo "call":

* ### Acciones de odoo (ir.actions.*); type = 'action', el atributo "call" debe corresponder a una acción tipica de odoo como acciones de ventana, url, o actions servers.

* ### Objeto; type = 'object', el atributo "call" debe corresponder a un metodo dentro del objeto "base.custom.menu" como funciona habitualmente en la vista kanban de odoo, dicho metodo retorna una accion, similar al action server.

```
    class CustomMenu(models.Model):
	    _inherit = 'base.custom.menu'

        def my_object_action(self):
            user = self.env.user
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'res.users',
                'name': 'Users',
                'view_mode': 'tree,form',
            }
```

* ### Texto de información; type = 'info', el atributo "call" debe corresponder a un metodo dentro del objeto "base.custom.action" el cual retorna texto o contenido html a ser renderizado en el contenedor.

```
    class CustomAction(models.Model):
        _inherit = 'base.custom.action'

        def my_action_info_text(self, action_id):
            return f'<span>{self.env.user.name}</span>'

```

* ### Javascript; type = 'js', el atributo "call" debe corresponder a una accion dentro del KanbanController del ERP.

 ### Para ello define archivo js con la extension del kanban controller y extender:

```
    odoo.define('my_custom_app.KanbanController', function (require) {
        "use strict";

        var KanbanController = require('web.KanbanController');

        KanbanController.include({
            custom_events: _.extend({}, KanbanController.prototype.custom_events, {
                my_custom_action_js: '_onClickMyCustomAction',
            }),
            
            _onClickMyCustomAction: function(event){
                return;
            }
        });
    });
```
