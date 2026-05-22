# -*- coding: utf-8 -*-
import hashlib, random, secrets

from odoo.addons.phone_validation.tools import phone_validation
from odoo import fields

class Form(object):
    def __init__(self, env, model):
        self.env = env
        if isinstance(model, str):
            self.model = model
            self.object = env[model]
        else:
            self.model = model._name
            self.object = model

    def _filter_fields(self, post, fields=[]):
        fields = [ x for x in self.object._fields ]
        rvalues = {}
        for k, v in post.items():
            if k in fields:
                rvalues[k] = v
        return rvalues

    def filter_fields(self, post, fields=[]):
        self.values = self._filter_fields(post, fields)
        return self

    def create(self):
        return self.object.create(self.values)

    def write(self):
        self.object.write(self.values)
        return self.object

def float_to_time(float_time, mode='24'):
    endmark = ''
    hours, minutes = divmod(float_time * 60, 60)
    if mode == '12':
        endmark = ' AM'
        if hours >= 12:
            endmark = ' PM'
        if hours > 12:
            hours -= 12
    if float_time <= 0:
        endmark = ''
    return '{0:02.0f}:{1:02.0f}'.format(hours, minutes) + endmark

def time_to_float(datetime_object):
    times = datetime_object.strftime('%H:%M').split(':')
    minutes = int((int(times[1]) / 60) * 100)
    return float( times[0] + '.' + str(minutes) )

def phone_format(number, country):
    if not country:
        return number
    return phone_validation.phone_format(
        number,
        country.code if country else None,
        country.phone_code if country else None,
        force_format='INTERNATIONAL',
        raise_exception=False
    )

def phone_format_odoo(odoo, number):
    return phone_format(number, odoo.country_id or odoo.env.user.company_id.country_id)

def format_currency(amount):
    if isinstance(amount, float):
        currency = "{:,.2f}".format(amount)
        int_part = currency.split('.')[0]
        dec_part = currency.split('.')[1]
        return int_part.replace(',', '.') + ',' + dec_part
    return amount

def try_action(callback, record=None):
    try:
        res = {}
        res_call = callback()
        if isinstance(res_call, dict):
            res.update(res_call)
        elif res_call != None and type(res_call) != 'boolean':
            record = res_call

        if record:
            res['id'] = record if isinstance(record, int) else record.id
        res['status'] = 'ok'
        return res
    except Exception as e:
        return {
            'status': 'failed',
            'message': e
        }


def default_hash(c=None):
    if isinstance(c, str):
        return hashlib.new("sha1", c.replace(' ', '').lower().encode()).hexdigest()
    return secrets.token_hex(32) + secrets.token_hex(16)

import pytz

def format_tz(self,  date_from):
    user_tz = self.env.user.tz or 'UTC'
    tz = pytz.timezone(user_tz)
    return fields.Datetime.context_timestamp(self, fields.Datetime.from_string(date_from)).astimezone(tz)

def get_today_domain(self, field):
    # Zona horaria de Venezuela
    tz = pytz.timezone('America/Caracas')
    
    # Obtener la fecha/hora actual en UTC (naive datetime)
    now_utc = fields.Datetime.now()
    
    # Convertir a datetime con zona horaria (aware)
    utc_aware = pytz.UTC.localize(now_utc)
    now_vzla = utc_aware.astimezone(tz)
    
    # Obtener inicio y fin del día en hora de Venezuela
    start_of_day_vzla = now_vzla.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day_vzla = now_vzla.replace(hour=23, minute=59, second=59, microsecond=0)
    
    # Convertir de vuelta a UTC (naive datetime para dominio de Odoo)
    start_utc = start_of_day_vzla.astimezone(pytz.UTC).replace(tzinfo=None)
    end_utc = end_of_day_vzla.astimezone(pytz.UTC).replace(tzinfo=None)
    
    return [
        (field, '>=', start_utc),
        (field, '<=', end_utc),
    ]


from datetime import datetime
from dateutil.relativedelta import relativedelta


def get_session_by_turns(self, turns, start_at, stop_at=None, use_date_session=False):
    PosSession = self.env['pos.session']
    date_zero = datetime.combine(start_at, datetime.min.time()) + relativedelta(hours=4)
    
    if not stop_at:
        stop_at = start_at

    date_to = datetime.combine(stop_at, datetime.max.time())

    dates_group = {}

    while date_zero <= date_to:
        date_key = date_zero.strftime('%d/%m/%Y')
        dates_group[date_key] = {
            'turns': [], 
            'orders': self.env['pos.order'], 
            'sessions': self.env['pos.session']
        }

        # por dia/turno
        for turn in turns:
            if not use_date_session:
                hours_dif = turn.check_out - turn.check_in
                if turn.check_in > turn.check_out:
                    hours_dif = (24 - turn.check_in) + turn.check_out

                start_at = date_zero + relativedelta(hours=turn.check_in - 2)
                start_end = date_zero + relativedelta(hours=turn.check_in + hours_dif)

                domain = [
                    ('turn_id', '=', turn.id), 
                    ('start_at', '>=', start_at),
                    ('start_at', '<=', start_end),
                ]
            else:
                domain = [
                    ('turn_id', '=', turn.id), 
                    ('date_session', '>=', date_zero.date()),
                    ('date_session', '<=', date_zero.date()),
                ]

            sessions = PosSession.search(domain)

            dates_group[date_key]['turns'].append({
                'sessions': sessions,
                'turn': turn,
                # 'start_at': start_at,
                # 'stop_at': start_end,
            })

            dates_group[date_key]['sessions'] += sessions
            dates_group[date_key]['orders'] += sessions.mapped('order_ids')

        date_zero += relativedelta(days=1)
    return dates_group
