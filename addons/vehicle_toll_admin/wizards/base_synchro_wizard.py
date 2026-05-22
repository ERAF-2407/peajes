# modulos importados de python
import xmlrpc.client
from xmlrpc.client import ServerProxy
from datetime import datetime, timedelta
import tqdm
import time, logging
# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.base_synchro.wizard.base_synchro import RPCProxy
_logger = logging.getLogger(__name__)


FIELDS_TO_EXCLUDE = ['create_uid', 'create_date', 'write_uid', 'write_date', '__last_update', 'id']

class BaseSynchro(models.TransientModel):
    _inherit = "base.synchro"

    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def _filter_values(self, values):
        '''
            Aplicar filtro recursivo sobre conjuntos de valores
            @param {dict} values
            @return {dict}
        '''
        res = {}
        for field, value in values.items():
            # if field in FIELDS_TO_EXCLUDE or value == '__remove__' or field in ('__key__', '__options__', '__new_id__'):
            if self._is_invalid_field(field) or value == '__remove__':
                continue
            res[field] = value
        return res

    # def _filter_fields(self, fields):
    #     res = []
    #     for field in fields:
    #         if self._is_invalid_field(field):
    #             continue
    #         res.append(field)
    #     return res

    def _is_invalid_field(self, field):
        return field in FIELDS_TO_EXCLUDE or field in ('__key__', '__options__', '__new_id__')

    def _upload_info(self, options, action=None):
        '''
            Subir informacion la base de datos local o remota
            @param {dict} options
            @param {string} action u|d|b
        '''
        if self._context.get('not_apply_upload'):
            return

        model_name = options['model']
        instance = self.env[model_name].with_context(synchronizing=True)
        self._object_line[model_name] = []
        tqdmbar = tqdm.tqdm(options['records'])
        for record in tqdmbar:
            tqdmbar.set_description("Processing %s(%s)" % (model_name, str(record['id'])) )
            for field, value in record.items():
                # evluar campos relacionales
                ttype = options['relational_fields'].get(field, {}).get('ttype')
                if ttype:
                    sub_model = options['relational_fields'][field]['relation']
                    sub_records = self._map.get(sub_model, {}).get('records', [])
                    if sub_model == 'res.company':
                        new_ids = [self.company_id.id]
                    else:
                        in_map = self._search_in_map(sub_records, sub_model, value)
                        new_ids = self._get_new_ids(in_map)
                        if not new_ids and in_map:
                            o = [o for o in self._objects if o['model'] == sub_model and o['action'] == action]
                            if o and not o[0]['register']:
                                new_ids = self.env[sub_model].search([('token', 'in', [row['token'] for row in in_map])]).ids
                    if ttype == 'many2one' and new_ids:
                        record[field] = new_ids[0]
                    elif ttype in ('many2many', ) and new_ids:
                        record[field] = [(6, 0, new_ids)]
                    else:
                        record[field] = '__remove__'
                elif isinstance(value, list):
                    # clear invalid related fields
                    record[field] = '__remove__'
            new, values = self._upload_info_saving(instance, record, options['register'], options['update'])
            if new == None or not values:
                continue
            self._update_map(model_name, record['id'], new.id)
            self._object_line[model_name].append( (record['id'], new.id, values) )

    def _upload_info_saving(self, instance, record, register, update):
        '''
            Crear|Actualizar|Buscar registros asociados en base a si es o no un modelo que
            debe ser registrado.
            @param {Model} instance : Instancia del modelo actual
            @param {dict} record
            @param {bool} register
            @param {bool} update
            @return {tuple} : (Model new register, Filtered Record values)
        '''
        values = self._filter_values(record)
        new = instance

        if not self.env['res.config.settings'].remote_mode():
            # en la instancia local, no aplica el update false ya que representan un proceso solo de carga de
            # datos en la instancia local luego de ser registrada.
            update = True

        if not register:
            if 'token' in values:
                new = instance.search([('token', '=', values['token'])])
            if not new:
                new = instance.search([('id', '=', record['id'])])
            if not new:
                return None, values
        elif 'token' in values:
            new = instance.search([('token', '=', values['token'])])
            if new:
                del values['token']
                if not update:
                    return new, values

                to_write = self._get_changes(new, values)
                if to_write:
                    new.write(to_write)

        if register and not new:
            new = instance.create(values)
        return new, values

    def _get_changes(self, record, values):
        '''
            Evalua los valores existentes y extrae solo aquellos que han obtenido cambios
            en funcion del registro.
            @param {Model} record
            @param {dict} values
            @return {dict}
        '''
        to_write = {}
        for x, v in values.items():
            a, b = record[x], v
            if isinstance(v, list):
                a, b = a.ids, v[0][2]
                a.sort()
                b.sort()
            elif 'api' in str(type(a)).split('.'):
                a = a.id
            if a != b:
                to_write[x] = v
        return to_write

    @api.model
    def push_from_local(self, company_prefix, objects, _map, sync_models=[]):
        '''
           Colecta la data enviada desde el metodo principal y enlaza con la compania principal.
           @param {string} company_prefix : Prefijo obtenido de la sincronizacion inicial
           @param {object} _map : Objeto de recursos de opcions y registros.
           @return dict
        '''
        self = self.with_context(massive=_map.get('massive'))
        self.company_id = self.env['res.company'].search([('prefix', '=', company_prefix)])
        if not self.company_id:
            return {
                'status': False,
            }
        
        self._synchronizable_models = sync_models
        self._objects = objects
        self._map = _map
        self._object_line = {}
        for model, options in _map.items():
            self._upload_info(options, 'u')
        return {
            'status': True,
            'results': self._object_line,
        }

    def _download_info(self, options, company):
        '''
            Maneja la informacion descargada de los elementos que seran descargado generando
            el mapa que es procesable en la respuesta del servidor.
            @param {dict} options
            @param {res.company} company
            @return {dict}
        '''
        model_name = options['model']
        self = self.with_context(massive=options.get('massive'))
        self.company_id = company
        # tokens = options['records']
        domain = []
        if options['domain']:
            domain += eval(options['domain'])

        if options['synchronize_date'] and options['register']:
            dt = datetime.strptime(options['synchronize_date'], '%Y-%m-%d %H:%M:%S') - timedelta(hours=4)
            domain.append( ('write_date', '>', dt) )

        cleanups = options.copy()
        del cleanups['records']
        res = self.__prepare_result_map_data(model_name, [], domain, [], cleanups)
        res['register'] = options['register']
        res['update'] = options['update']
        return res

    @api.model
    def download_from_remote(self, company_prefix, objects, _map, sync_models):
        '''
            Descarga y prepara la data desde el servidor remoto al local, creando un mapa
            que es recibido y procesado a manera inversa del 'upload' action.
            @param {string} company_prefix
            @param {string} action
            @param {object} _map
            @param {list} sync_models : Modelos sincronizables (para evitar rebusqueda en el servidor remoto)
        '''
        company = self.env['res.company'].search([('prefix', '=', company_prefix)])
        if not company:
            return {
                'status': False,
            }
        
        self._objects = objects
        self._map = _map
        self._synchronizable_models = sync_models
        result = []
        object_line = {'u': {}, 'd': {}, 'b': {}}
        for model, options in _map.items():
            object_line['d'][model] = self._download_info(options, company)
        return {
            'status': True,
            'results': object_line,
        }

    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------

    def action_cron_all_sync(self):
        '''
            Metodo ejecutado por el cron para la activacion masiva de regisros.
        ''' 
        if self.env['res.config.settings'].remote_mode():
            # No ejecutable en entorno remoto
            return False
        self = self.new()
        self.server_url = self.env.ref('vehicle_toll_admin.base_remote_synchro_server').id
        self.user_id = self.env.uid
        self.action_sync_masive()

    def _get_actions(self):
        '''
            Obtener claves y valores de acciones.
            @return {dict}
        '''
        return {
            'prepare_u': self._prepare_upload_data, 'send_u': self._send_upload_data,
            'prepare_d': self._prepare_download_data, 'send_d': self._send_download_data,
            'prepare_b': self._prepare_both_data, 'send_b': self._send_both_data,
        }

    def rpc(self):
        '''
            Activar llamado al rpc
        '''
        return RPCProxy(self.server_url)

    def action_sync_masive(self):
        '''
            Actualizar objetos de forma masiva
        '''
        domain = [('server_id', '=', self.server_url.id), ('massive', '=', True)]
        self.with_context(massive=True)._action_sync(domain)        

    def action_sync(self):
        ''' 
            Action para realizar la sincrinizacion de los objetos cargados y configurados en la db local
            y enviarlos a la remota.
            @return {dict} action window
        '''
        if not self.env.user.company_id.prefix:
            self.env.ref('vehicle_toll_admin.base_remote_synchro_server').action_synchronize_company()

        start = time.perf_counter()
        self.action_sync_masive()
        finish = time.perf_counter()
        self.direcction = '<span class="text-danger text-center"> Finalizado en %s Segundos.</span>' % (round(finish - start, 2))
        return {
            "binding_view_types": "form",
            "view_mode": "form",
            "res_model": self._name,
            'res_id': self.id,
            "view_id": self.env.ref('base_synchro.view_base_synchro').id,
            "type": "ir.actions.act_window",
            "target": "new",
        }

    def _action_sync(self, domain):
        ''' 
            Action para realizar la sincronizacion de los objetos cargados y configurados en la db local
            y enviarlos a la remota.
            @param {list} domain : Dominio para los objetos a sincronizar.
        '''
        self._action_generate_objects(domain)
        self._action_generate_map()
        self._action_send_rpc()

    def _action_generate_objects(self, domain):
        '''
            Generar objetos a ser buscados y evaluados para el servidor remoto
            @param {list} domain
        '''
        self.objects = self.env['base.synchro.obj'].search(domain, order='sequence asc')
        self._objects = []
        for o in self.objects:
            self._objects.append({
                'model': o.model_id.model,
                'action': o.action,
                'register': o.register,
                'update': o.update,
            })
        self._synchronizable_models = list(set([o.model_id.model for o in self.objects] + ['res.company']))

    def _action_generate_map(self):  
        '''
            Generar mapa de objetos a ser enviado
            @return {dict}
        '''
        actions = self._get_actions()
        maps = {'u': {}, 'd': {}, 'b': {} }
        # Armado de data en modo {action:{model: options:{}}}
        # como un mapa a ser enviado al metodo principal de forma dinamica
        # segun el key del action u|d|b
        for o in self.objects:
            model_name = o.model_id.model
            self.set_avoids(o)
            maps[o.action][model_name] = actions['prepare_' + o.action](o, model_name)
        self.generated_maps = maps

    def _action_send_rpc(self):
        '''
            Enviar mapas a la peticion rpc
        '''
        actions = self._get_actions()
        rpc = self.rpc()
        remote_object = rpc.get(self._name)
        # Para cada accion se llama el action asiociado como {u|d|b}_send
        # enviar descarga y luego cargar informacion local
        actions['send_d'](remote_object, self.generated_maps['d'])
        actions['send_u'](remote_object, self.generated_maps['u'])
        self._action_doned_rpc(remote_object)

    def _action_doned_rpc(self, remote_object):
        '''
            Registrar fecha de procesamiento en el objeto sincronizado
            @param {BaseSynchroObj} remote_object : Objeto remoto que fue sincronizado
        '''
        massive = self._context.get('massive')
        now = fields.Datetime.now()
        for o in self.objects:
            if o.update_date_in_massive:
                o.write({'synchronize_date': now})

    def set_avoids(self, o):
        '''
            Setear el valor de los campos a omitir segun el contexto.
            @param {BaseSynchroObj} o
            @return {self}
        '''
        if self._context.get('massive'):
            avoids = o.massive_avoid_ids.mapped('name')
        else:
            avoids = o.avoid_ids.mapped('name')
        self.avoids = avoids
        return self

    def get_avoids(self):
        '''
            Obtener el valor de avoids
        '''
        return self.avoids

    #-------------- Metodos auxiliares Varios ---------
    def __prepare_result_map_data(self, model_name, avoids=[], domain=[], fields=[], cleanups={}):
        '''
            Prerar un mapa de datos que sera enviado o recibido en las peticiones
            @param {string} model_name
            @param {list} avoids : Campos a remover
            @param {list} domain
            @param {list} fields: Campos a filtrar
            @param {dict} cleaups : Un objecto con las configuraciones de {objs, searchable_fields, relational_fields, date_fields}
            @return {dict}
        '''
        if not cleanups:
            objs, search_fields, rel_fields, date_fields = self._cleanup_fields(model_name, avoids)
        else:
            objs, search_fields, rel_fields, date_fields = cleanups.get('objs', False), cleanups['searchable_fields'], cleanups['relational_fields'], cleanups.get('date_fields', False)
        if not fields:
            fields = search_fields

        if model_name == 'res.users':
            fields.append('token')

        fields = list(set(fields))
        results = []
        instance = self.env[model_name]

        tqdmbar = tqdm.tqdm(instance.search_read(domain, fields=fields, limit=20000, order='id asc')) 
        for record in tqdmbar:
            tqdmbar.set_description("Processing %s(%s,)" % ( model_name, str(record['id']) ) )
            r_read = self._sanitize(record)
            results.append(r_read)

        return {
            'model': model_name,
            'records': results,
            'searchable_fields': search_fields,
            'relational_fields': rel_fields,
            'objects': objs,
            'massive': self._context.get('massive', False),
        }        

    def _prepare_upload_data(self, o, model_name):
        '''
            Preparar la data para ser enviada
            @param {BaseSynchroObj} o
            @param {string} model_name
        '''
        domain = []
        if o.domain:
            domain += eval(o.domain)

        # @todo: revisar este punto
        if o.synchronize_date and o.register:
            # TODO: Ajustear horas
            d = o.synchronize_date - timedelta(hours=4)
            # d = o.synchronize_date
            domain += ['|', ('write_date', '>', d), ('create_date', '>', d)]
        res = self.__prepare_result_map_data(model_name, self.get_avoids(), domain)
        res['register'] = o.register
        res['update'] = o.update
        return res

    def _prepare_download_data(self, o, model_name):
        '''
            Preparar el mapa local a enviar para al servidor remoto
            @param {BaseSynchroObj} o
            @param {string} model_name
            @return {dict}
        '''
        domain = [('id', '=', -1)]
        # if o.domain:
        #     domain = eval(o.domain)
        res = self.__prepare_result_map_data(model_name, self.get_avoids(), domain, ['id', 'token'])
        res['register'] = o.register
        res['update'] = o.update
        res['domain'] = o.domain
        res['synchronize_date'] = False if not o.synchronize_date or self._context.get('download_all_data') else o.synchronize_date
        return res

    def _prepare_both_data(self, o, model_name):
        pass

    def _send_upload_data(self, RemoteSynchro, _map):
        '''
            Enviar registro de datos mapeado al servidor remoto action 'u' para recepcion de la data
            @param {BaseSynchroObj} RemoteSynchro : Instancia de base.synchro.obj
            @param {dict} _map: Mapa de datos a enviar
        '''
        result = RemoteSynchro.push_from_local(self.env.user.company_id.prefix, self._objects, _map, self._synchronizable_models)
        status = result.get('status')
        def __unpack_map(data):
            for m, d in data.items():
                obj = self.objects.filtered(lambda o: o.model_id.model == m)
                if isinstance(d, list) and d:
                    set_list = [[_d] for _d in d if not isinstance(_d, list)]
                    for r in set_list:
                        if isinstance(r, list):
                            self.env['base.synchro.obj.line'].create({
                                "obj_id": obj.id,
                                "local_id": r[0],
                                "remote_id": r[1],
                            })
                elif isinstance(d, dict) and d:
                    __unpack_map(d)

        if status and result.get('results'):
            del result['status']
            for model, data in result.items():
                __unpack_map(data)
            return True
        return False

    def _send_download_data(self, RemoteSynchro, _map):
        '''
            Enviar registro de datos mapeado al servidor remoto action 'd' para recepcion de la data
            @param {BaseSynchroObj} RemoteSynchro : Instancia de base.synchro.obj
            @param {dict} _map: Mapa de datos a enviar
        '''
        result = RemoteSynchro.download_from_remote(self.env.user.company_id.prefix, self._objects, _map, self._synchronizable_models)
        self.downloaded_data = False
        if result.get('status'):
            result_map = result['results']['d']
            self._object_line = {}
            self._map = result_map
            self.downloaded_data = result_map
            self.company_id = self.env.user.company_id
            for model, options in result_map.items():
                self._upload_info(options, 'd')

    def _send_both_data(self, RemoteSynchro, _map):
        pass

    def _search_in_map(self, records, model, ids):
        '''
            Buscar un elemento en el mapa de registros
            @param {object} records : Linea de sub registros
            @param {string} model
            @param {list} 
        '''
        # keys = list(map(lambda id: '%s_%s' % (model, str(id)), ids if isinstance(ids, list) else [ids] ))
        ids = ids if isinstance(ids, list) else [ids]
        return list(filter(lambda r: r['id'] in ids, records)) or None

    def _get_new_ids(self, in_map_records):
        '''
            Extraer los __new_id__ del mapa de registros
            @param {object} in_map_records : Busqueda resultante del mapa
            @return {list} : Lista de ids encontradas
        '''
        if not in_map_records:
            return []
        ids = []
        for r in in_map_records:
            if '__new_id__' in r:
                ids.append(r['__new_id__'])
        return ids

    def _update_map(self, model, old_id, new_id):        
        '''
            Actualizar mapa de registros agregando el key __new_id__ para el nuevo id creado
            @param {string} model
            @param {int} old_id
            @param {int} new_id
            @return {boolean}
        '''
        for i, r in enumerate(self._map.get(model, {}).get('records', [])):
            if r['id'] == old_id:
                self._map[model]['records'][i]['__new_id__'] = new_id
                return True
        return False

    def _prepare_synchronizable_fields(self, model_name, avoid_fields):
        '''
            Extrae los campos sincronizables del model
            @param {string} model_name
            @param {list} avoid_fields
            @return {list}
        '''
        res = []
        self._cr.execute("SELECT name, ttype, relation, relation_field, relation_table FROM ir_model_fields WHERE model = '%s' AND store != false order by name asc" % model_name)
        for row in self._cr.dictfetchall():
            if row['name'] in avoid_fields or row['relation'] and row['relation'] not in self._synchronizable_models:
                continue
            res.append(row)

        if model_name == 'res.users':
            res.append({
                'name': 'synchronizable',
                'ttype': 'boolean',
                'relation': False,
                'relation_field': False,
                'relation_table': False,
            })
        return res

    def _cleanup_fields(self, model_name, avoid_fields):
        '''
            Devuelve una tupla de 4 elementos, objetos mapeables, campos, campos relacionales y campos de fechas
            @param {string} model_name
            @param {list} avoid_fields : Campos a ser ignorados
            @return {tuple} objects, fields, relational_columns, date_fields
        '''
        object_fields = self._prepare_synchronizable_fields( model_name, avoid_fields)
        columns_to_search = []
        objects = {}
        relational_columns = {}
        date_fields = []
        for column in object_fields:
            ttype = column['ttype']
            if column['name'] not in FIELDS_TO_EXCLUDE and ttype != 'binary':
                if ttype in ('one2many', 'many2one', 'many2many'):
                    relational_columns[column['name']] = self._sanitize(column)
                elif ttype in ('date', 'datetime'):
                    date_fields.append(column['name'])
                # columns_to_search.append(column['name'])
                objects[column['name']] = self._sanitize(column)
        return objects, list(objects.keys()), relational_columns, date_fields

    def _sanitize(self, records):
        '''
            Limpia las entradas None a False
            @param {list} records
            @return {list} cleared
        '''
        as_list = True
        if isinstance(records, dict):
            records = [records]
            as_list = False
        for i, rec in enumerate(records):
            for k, v in rec.items():
                if v is None:
                    records[i][k] = False
        if len(records) == 1 and not as_list:
            records = records[0]
        return records
        

    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------

    direcction = fields.Html()

    #-------------- Constrains --------------