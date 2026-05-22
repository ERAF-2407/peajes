# -- Barcode
import base64, random
import barcode
from barcode.writer import ImageWriter

class Barcode():

    VALID_CHARS = '1,2,3,4,5,6,7,8,9,0'

    def __init__(self, this, code=None, options={}):
        self.__odoo = this
        self.__code = code
        self.__image = None
        self.set_options(options)

    def set_options(self, options={}, defaults=True):
        _defaults = {
            'module_width': 0.15,  # Ancho de cada modulo (barra)
            'module_height': 6.0,  # Altura de cada modulo (barra)
            'quiet_zone': 1.0,  # Ancho de la zona tranquila en cada lado
            'font_size': 3,  # Tamaño del texto debajo del código de barras (0 para eliminar el texto)
            'text_distance': 0.5,  # Distancia entre el codigo de barra y el texto
            'background': 'white',  # Background color
            'foreground': 'black',  # Foreground color
            'write_text': True  # Si desea escribir el texto debajo del código de barras
        }
        if defaults:
            for k, v in _defaults.items():
                options.setdefault(k, v)
        self.__options = options
        return self

    def set_code(self, prefix_key='', length=6):           
        code = ''
        choiseable = self.VALID_CHARS.split(',')
        for i in range(0, length):
            code += random.choice(choiseable)           
        self.__code = prefix_key + code
        return self
    
    def set_basic_code(self, code):
        self.__code = code
        return self
    
    def get_code(self):
        return self.__code
   
    def generate(self):
        code128 = barcode.get_barcode_class('code128')
        image = code128(self.__code, writer=ImageWriter()).render(self.__options)
        path = image._dump(format='PNG', **self.__options)
        with open(path, 'rb') as f:
            self.__image = f.read()
            f.close()
        return self

    def as_attachment(self, field_name='barcode_id'):
        attachment = self.__odoo.env['ir.attachment'].create({
            'name': f'barcode_user_{self.__odoo.name}',
            'type': 'binary',
            'datas': base64.b64encode(self.__image),
            'res_id': self.__odoo.id,
            'res_model': self.__odoo._name,
        })
        self.__odoo[field_name] = attachment.id
        return True
    
