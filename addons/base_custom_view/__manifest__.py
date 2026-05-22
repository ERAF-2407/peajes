# -*- coding: utf-8 -*-
{
    'name': "Custom Base View",

    'summary': """
        Custom base view module
    """,

    'description': """
        Module base custom view
    """,

    'author': "Alcaravan S.A. <jonathanperezy19@gmail.com>",
    'website': "",

    # Categories can be used to filter modules in modules listing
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

        'views/custom_menu_view.xml',
        'views/assets.xml',
    ],
    # only loaded in demonstration mode
    'demo': [],
    'qweb': [
    ],
}   
