import requests
import json
import pandas as pd
from datetime import datetime, timedelta

class FreedomBroker:
    __BROKER_URL = 'https://tradernet.com/api/'
    login = False
    answer_text = ''
    __auth_data = {}
    __user_data = {} #может нужно будет потом
    #далее для отладки, в продакшен закомментировать!
    #debug_auth_data = {}

    def __init__(self, user_name, password):
        login_param = {
            'login': user_name,
            'password': password,
            'rememberMe': 1,
        }
        #print('Один момент, автаризуемся на сайте......')
        r = requests.post(self.__BROKER_URL +  'check-login-password', login_param)
        # r = requests.post('https://trade.almaty-ffin.kz/api/check-login-password', login_param)
        if r.status_code != 200:
            self.answer_text =  f'Ошибка подключения  к сайту, ошибка: {r.text}'
        else:
            tmp = json.loads(r.text)  # eval(r.text)
            if 'error' in tmp:
                #если ошибка авторизации
                self.answer_text = tmp['error']
                return
            self.__auth_data = {'SID': tmp['SID'], 'userId': tmp['userId']}
            self.login = True
            self.__user_data = tmp
            self.debug_auth_data = tmp
            self.answer_text =  f'авторизация прошла успешно: {r.text}'

    def get_data(self, date_from, date_to, _id, interval=1440, limit=0):
        """1 параметр - стартовая дата в формате ДД.ММ.ГГГГ,
          2 параметр - стартовая дата в формате ДД.ММ.ГГГГ,
          3 параметр - идентификатор ценной бумаги - KZTO.KZ,
          4 параметр - интервал в минутах[1, 5, 15, 60, 1440]"""
        if not self.login:
            return None

        if limit>0:
            now = datetime.now()
            # date_list = [now - timedelta(minutes=interval * i) for i in range(200)]
            # date_from = date_list[-1] if date_list else now
            tmp_interval = 0
            if interval == 60:
                tmp_interval = interval * 8
            elif interval == 1440:
                tmp_interval = interval * 2
            else:
                tmp_interval = interval
            date_tmp = now - timedelta(minutes = tmp_interval * limit)
            date_from = date_tmp.strftime("%d.%m.%Y")
            # now = now + pd.Timedelta(days=1)
            date_to = now.strftime("%d.%m.%Y")

        r_dict = {
            'cmd': 'getHloc',
            # 'SID' : aut_data['SID'],
            'params': {
                "userId": self.__user_data['userId'],
                "id": _id,  # "FB.US",
                "count": -1,
                "timeframe": interval , #  интервал в минутах[ 1, 5, 15, 60, 1440 ]
                "date_from": str(datetime.strptime(date_from, "%d.%m.%Y")),
                #все работает, не работает на маленьких выборках....
                "date_to": str(datetime.strptime(date_to, "%d.%m.%Y")), # хрен пойми почему не срабатывает - нужно разобраться!
                "intervalMode": 'ClosedRay'
            }

        }

        r = requests.get(self.__BROKER_URL, {'q': json.dumps(r_dict, separators=(',', ':'))})
        if r.status_code != 200:
            self.answer_text = f'Ошибка подключения  к сайту, ошибка: {r.text}'
            return None

        t = json.loads(r.text)
        df = pd.DataFrame(t["hloc"][_id], columns=['high', 'low', 'open', 'close'])
        df["volume"] = t["vl"][_id]
        df.insert(0, 'date', t['xSeries'][_id])
        df['date'] = df['date'].apply( lambda x: datetime.fromtimestamp(x).strftime('%Y-%m-%d %H:%M:%S') )
        #df['date'] = pd.to_datetime(df['date'], unit='ms')
        print(11)
        self.answer_text = f'данные получены: {r.text}'
        if limit > 0:
            return df.tail(limit).reset_index()
        else:
            return df

    def get_user_stock_list(self, list_name='autoTrading'):
        """
        list_name - название списка из которого будем дергать тикеты,
        возвращает список акций пользователя в виде списка
        :return:

        """
        if not self.login:
            return None
        r_dict = {
            'cmd': 'getUserStockLists',
            'SID': self.__user_data['SID'],
        }

        r = requests.get(self.__BROKER_URL, {'q': json.dumps(r_dict, separators=(',', ':'))})
        if r.status_code != 200:
            self.answer_text = f'Ошибка подключения  к сайту, ошибка: {r.text}'
            return None
        _tickers = []
        t = json.loads(r.text)
        for tickers in t['userStockLists']:
            if list_name == 'all':
                _tickers.append(tickers['tickers'])
            else:
                if tickers['name'] == list_name:
                    _tickers += tickers['tickers']

        return _tickers

    def get_top_tickets(self, type = "stocks", exchange="kazakhstan", gainers=1, limit=20):
        """возвращаем список самых торгуемых бумаг на определенной бирже
        type(str) - stocks(Акции), bonds(Облигации), futures(Фьючерсы), funds(Фонды), indexes(Индексы)
        exchange(str) - kazakhstan(Казахстан), europe(Европа), usa(Америка), ukraine(Украина), currencies(Валюта)
        gainers(int) - 1(Топ быстрорастущих), 0(Топ по объему торгов)
        limit(int) - количество выводимых

        """
        if not self.login:
            return None
        r_dict = {
            'cmd': 'getTopSecurities',
            'params': {
                "type": type,
                "exchange": exchange,
                "gainers": gainers,
                "limit": limit
            }
        }

        r = requests.get(self.__BROKER_URL, {'q': json.dumps(r_dict, separators=(',', ':'))})
        if r.status_code != 200:
            self.answer_text = f'Ошибка подключения  к сайту, ошибка: {r.text}'
            return None
        _tickers = [] # честно не помню нахрена объявлял....
        t = json.loads(r.text)

        return t['tickers']

    def get_ballance(self, curr='KZT'):
        """возвращаем сумму на счету
        curr(str) - сумму какой валюты вернуть ('KZT', 'RUR', 'USD')

        """
        if not self.login:
            return None
        r_dict = {
            'cmd': 'getPositionJson',
            'SID': self.__user_data['SID'],
            'params': {
            }
        }

        r = requests.get(self.__BROKER_URL, {'q': json.dumps(r_dict, separators=(',', ':'))})
        if r.status_code != 200:
            self.answer_text = f'Ошибка подключения  к сайту, ошибка: {r.text}'
            return None
        _tickers = [] # честно не помню нахрена объявлял....
        t = json.loads(r.text)
        summ = 0
        try:
            tmp = t['result']['ps']['acc']
        except KeyError:
            summ = 0
        for item in tmp:
            if item.get('curr') == curr:
                summ = item.get('s')
        print(summ)
        return summ

#     def put_trade_order(self, curr='KZT'):
#         """Отправка приказа для исполнения
# instr_name 	  	string 	Команда выполнения запроса. Инструмент, по которому выставляется приказ
# action_id 	  	int 	Команда выполнения запроса. Действие: 1 – Покупка (Buy); 2 – Покупка при совершении сделок с маржой (Buy on Margin); 3 – Продажа (Sell); 4 – Продажа при совершении сделок с маржой (Sell Short)*
# order_type_id 	  	int 	Команда выполнения запроса. Тип приказа: 1 – Рыночный Приказ (Market); 2 – Приказ по заданной цене (Limit); 3 – Рыночный Стоп-приказ (Stop); 4 – Стоп-приказ по заданной цене (Stop Limit)
# qty 	  	int 	Команда выполнения запроса. Количество в приказе
# limit_price 	  	null|float 	Команда выполнения запроса. Лимитная цена. Необязательный параметр
# stop_price 	  	null|float 	Команда выполнения запроса. Стоп цена. Необязательный параметр
# expiration_id 	  	int 	Команда выполнения запроса. Экспирация приказа: 1 – Приказ «до конца текущей торговой сессии» (Day); 2 – Приказ «день/ночь или ночь/день» (Day + Ext); 3 – Приказ «до отмены» (GTC, до отмены с участием в ночных сессиях)
# user_order_id 	  	null|int 	Команда выполнения запроса. Пользовательский id приказа. Необязательный параметр
#
#         """
#         if not self.login:
#             return None
#         r_dict = {
#             'cmd': 'putTradeOrder',
#             'SID': self.__user_data['SID'],
#             'params': {
#                 "instr_name"(string): "AAPL.US",
#                 "action_id"(int): 1,
#                 "order_type_id"(int): 2,
#                 "qty"(int): 100,
#                 "limit_price"(?float): 40,
#                 "stop_price"(?float): 0,
#                 "expiration_id"(int): 3,
#                 "user_order_id"(?int): 146615630
#             }
#         }
#
#         r = requests.get(self.__BROKER_URL, {'q': json.dumps(r_dict, separators=(',', ':'))})
#         if r.status_code != 200:
#             self.answer_text = f'Ошибка подключения  к сайту, ошибка: {r.text}'
#             return None
#         _tickers = [] # честно не помню нахрена объявлял....
#         t = json.loads(r.text)
#         summ = 0
#         try:
#             tmp = t['result']['ps']['acc']
#         except KeyError:
#             summ = 0
#         for item in tmp:
#             if item.get('curr') == curr:
#                 summ = item.get('s')
#         print(summ)
#         return summ






#Далее идут индикаторы
    def get_elder_index(self, data, timeperiod=13):
        """Возвращает список с индекс силы Элдера, при желании можно сконкатенировать с основным датафреймом полученным
        в этом классе ВНИМАНИЕ!!!! volume, close, high, low все с маленькой буквы
        на вход подается датафрейм и TIMEPERIOD - нужен для расчета экспаницеального скользящего среднего"""
        force_index, price_change, out_data = [], [], []
        price_change = data['close'].diff()
        #Рассчитать сырой индекс силы
        force_index = price_change * data['volume']
        #Сгладить индекс с помощью EMA (например, за 13 периодов)
        out_data = force_index.ewm(span=timeperiod, adjust=False).mean()
        return out_data

    def get_NHNL(self, data, timeperiod=10):
        """
        принемат на вход список
        Возвращает NHNL и NHNL сглаженную"""
        out_data, out_data_sma = [], []
        out_data = data['NHNL'] = data['high'] - data['low']
        out_data_sma = out_data.rolling(window=timeperiod).mean()
        return out_data, out_data_sma