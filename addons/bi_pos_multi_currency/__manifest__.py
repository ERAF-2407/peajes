# -*- coding: utf-8 -*-

{
    "name" : "POS Multi Currency payment in Odoo",
    "version" : "13.0.0.3",
    "category" : "point of sale",
    "depends" : ['base','point_of_sale'],
    "price": 29.00 ,
    'currency': "EUR",
    "data": [
    'security/ir.model.access.csv',
        'views/assests.xml',
        'views/pos_config_inherit.xml',
    ],
    'qweb': [
        'static/src/xml/pos.xml'
    ],
    "auto_install": False,
    "installable": True,
    "images":['static/description/Banner.png'],
}
