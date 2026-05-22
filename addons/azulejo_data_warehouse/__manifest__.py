# -*- coding: utf-8 -*-
{
    'name': "Azulejo Data Warehouse",

    'summary': """
        Azulejo Data Warehouse Center
    """,

    'description': """
        Module for Azulejo
    """,

    'author': "Alcaravan S.A.",
    'website': "",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/13.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': [
        'base',
    ],
    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'data/paymennt_method_data.xml',
        'reports/report_general_month.xml',
        'views/daily_collections_view.xml',
        'views/data_warehouse_toll.xml',
        'views/flow_payment_method.xml',
        'views/data_payment_method.xml',        
    ],

    # only loaded in demonstration mode
    'demo': [],
    'application': True,
    'qweb': [
    ],
}
