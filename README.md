# mason-u277065351

Проекты клиента, созданные Mason.

## Парсер новостей (`news_parser/`)

Собирает свежие новости из RSS-лент (по умолчанию Лента.ру, Ведомости, Хабр), сортирует по времени и сохраняет в красивую HTML-страницу с поиском, CSV (открывается в Excel) или JSON.

### Запуск

Нужен Python 3.8+ (https://www.python.org/downloads/), сторонние библиотеки не нужны.

**Windows, проще всего:** двойной клик по `news_parser/run.bat` — новости соберутся и откроются в браузере.

**Из командной строки:**

```bash
cd news_parser
python news_parser.py                       # 50 свежих новостей -> news.html
python news_parser.py --open                # то же + открыть в браузере
python news_parser.py -k нефть -k доллар    # только новости с этими словами
python news_parser.py -n 100 -o news.csv    # 100 новостей в Excel-таблицу
python news_parser.py -o news.json          # в JSON
```

### Свои источники

Отредактируйте `news_parser/sources.txt` — по одной ленте в строке в формате `Название | ссылка на RSS`.
