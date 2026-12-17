# Листинги 47f4ad9

Листинги А.7 и А.8 показывают фрагмент модуля contacts из одной сборки 47f4ad9. Путь к карте и имя класса страницы заменены обращениями к таблице строк. Для обфускации использован javascript-obfuscator 4.1.1 с параметром seed 5173. Файл contacts-B4k6FA2j.js

В листингах А.9 и А.10 показана функция serialize из core/repositories/mongo.py. Минификатор python-minifier 3.1.0 сохранил имя функции и сократил локальные имена и пробелы. Две независимые сборки серверного ZIP совпали побайтно.

Листинг А.7 – Vue до обфускации, фрагмент сборки Vite

```
const p="/assets/map-BpevhAqO.png",n={},o={class:"page-contacts"};
```

Листинг А.8 – Vue после обфускации, тот же фрагмент

```
const p=a0_0x1f8d5f(0xf8),n={},o={'class':a0_0x1f8d5f(0xf9)};
```

Листинг А.9 – Python до минификации, функция serialize

```
def serialize(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [serialize(item) for item in value]
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    return value
```

Листинг А.10 – Python после минификации, та же функция

```
def serialize(value):
	A=value
	if isinstance(A,ObjectId):return str(A)
	if isinstance(A,datetime):return A.isoformat()
	if isinstance(A,list):return[serialize(A)for A in A]
	if isinstance(A,dict):return{A:serialize(B)for(A,B)in A.items()}
	return A
```