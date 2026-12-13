# Лабораторна 4. Міграція бази даних (погодна БД, варіант 2 — стан повітря)

Датасет: [Global Weather Repository](https://www.kaggle.com/datasets/nelgiriyewithana/global-weather-repository) (Kaggle).

## Архітектура (Layered Architecture)

| Шар | Файл | Що робить |
|---|---|---|
| Конфігурація | `weather_app/config.py` | адреси PostgreSQL і MySQL |
| Дані (ORM) | `weather_app/models.py` | ORM-модель SQLAlchemy: `Weather`, `AirQuality` |
| Доступ до даних | `weather_app/repository.py` | усі запити до БД |
| Бізнес-логіка | `weather_app/services.py` | імпорт CSV, правило «чи варто виходити», звіт |
| Представлення | `weather_app/cli.py` | консольний інтерфейс |
| Міграції | `migrations/versions/0001..0003` | Alembic |

## Етапи (гілки git)

| Гілка | Міграція | Стан БД |
|---|---|---|
| `stage-1-one-table` | 0001 | одна таблиця `weather`, усе в купі |
| `stage-2-air-quality-table` | 0002 | стан повітря винесено в `air_quality` (дані переносяться) |
| `stage-3-go-outside` | 0003 | булева колонка `should_go_outside` |
| `stage-4-mysql` / `main` | — | ті самі міграції накочуються на MySQL, дві однакові БД |

## Команди

```
python -m weather_app.cli --db pg pipeline data/GlobalWeatherRepository.csv
python -m weather_app.cli --db mysql pipeline data/GlobalWeatherRepository.csv
python -m weather_app.cli compare
python -m weather_app.cli --db pg show --country Ukraine --date 2024-05-16
alembic -x db=mysql current
```
