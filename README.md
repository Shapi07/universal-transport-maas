<div align="center">

**АҚТӨБЕ　 /　 АКТОБЕ　 /　 AKTOBE**

# LezdeZheT

**One journey. Three ways to travel. One QR pass.**

Plan a bus ride across Aktobe, add a taxi to the station and catch a train to Atyrau, Astana, Almaty-1 or Oral.

[**Quick start**](#quick-start)　·　[**Try a journey**](#try-a-journey)　·　[**Демо на русском**](#демо-на-русском)　·　[**Architecture**](#architecture)　·　[**Technical guide**](docs/guide.md)

</div>

![LezdeZheT showing the transfer from bus 46 to bus 8 at Sapar on the way to Aktobe Airport](docs/images/aktobe.png)

<div align="center">

**16 searchable bus routes**　 ·　 **4 intercity destinations**　 ·　 **Қазақша / Русский / English**

<sub>Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · ODbL</sub>

</div>

LezdeZheT is a Mobility as a Service (MaaS) prototype for **Aktobe, Kazakhstan**. It works backwards from the train departure to find a way to the station, checks available seats and prices the whole journey before checkout.

> [!IMPORTANT]
> **Local demonstration only.** Schedules are estimates, fares and seat inventories are simulated, and QR passes work only inside the demo. The app does not charge passengers, dispatch drivers or sell railway tickets.

## Try a journey

Choose **Bus → Stops near me** to see the closest boarding point, routes and next stops without entering a destination. The browser checks up to five mapped platforms within 2 km by straight-line distance. Only services in the local dataset are shown.

Choose **Train → Intercity → Include station transfer**. Start at **ЖК Сункар**, select **Atyrau** and compare the routes. Here is one example from the demo with an open sleeper and Economy taxi.

| To the station | Leave home | At the station | Total including train |
| :--- | ---: | ---: | ---: |
| 🚌 Bus 46 | 15:10 | 16:10 | **5,980 ₸** |
| 🚌 Bus 46 → 🚕 Taxi | 15:30 | 16:27 | **6,620 ₸** |
| 🚕 Taxi | 16:15 | 16:27 | **6,760 ₸** |

All three options connect to the **16:57 train**. The planner allows at least 10 minutes between bus and taxi and a selectable 30, 45 or 60 minutes at the station. Sign in to book, then open **My passes** to see the itinerary and its single QR code.

| Taxi · choose a pickup point | Rail · compare departures |
| :---: | :---: |
| [![Taxi pickup map and Economy and Comfort estimates](docs/images/taxi.png)](docs/images/taxi.png) | [![Aktobe station board with departure times, arrivals and seat availability](docs/images/rail.png)](docs/images/rail.png) |
| Compare Economy and Comfort before booking. | Pick a date, destination and coach class. |

### When a connection changes

If an operator delays a train, the app checks the onward legs. In the suburban demo, a **25-minute delay** moves the taxi pickup from **09:25 to 09:50**. The passenger keeps the same QR pass and pays **0 ₸ extra**.

- The visible web tab checks for changes every 15 seconds and when you return to it.
- **My passes** shows the previous time, the updated time and a countdown based on the schedule.
- If a connection cannot be confirmed, the ticket flags the affected leg for assistance. The QR remains usable on confirmed legs.

### Демо на русском

1. Откройте **Автобус** и выберите **ЖК Сункар → Аэропорт**. На карте появятся маршруты № 46 и № 8 с пересадкой на «Сапаре».
2. Перейдите в **Поезд → Междугородние**. Выберите вагон и включите **С дорогой до вокзала**. Сравните время выезда и общую цену.
3. Войдите как пассажир, подтвердите демобронирование и откройте **Мои билеты**. Один QR-код действует на всех подтверждённых участках.

## Quick start

### Docker Compose

```sh
git clone https://github.com/Shapi07/universal-transport-maas.git
cd universal-transport-maas
docker compose up --build
```

| Service | Local URL |
| --- | --- |
| **Next.js** · main application | [localhost:3000](http://localhost:3000) |
| **FastAPI** · interactive API documentation | [localhost:8000/docs](http://localhost:8000/docs) |
| **Streamlit** · secondary client | [localhost:8501](http://localhost:8501) |

FastAPI creates the SQLite database and seeds the demo on startup. Data persists in `data/`. Run `docker compose down` to stop the services.

<details>
<summary><strong>Run without Docker · Python 3.11+ and Node.js 24</strong></summary>

From the cloned repository, start FastAPI in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

For Neon, replace the Uvicorn command above with the following after linking the repository with Neon CLI. Check the selected branch first. Startup creates tables and seeds demo records in that branch. Keep `.env.local` private and use a separate database for tests.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.api:app --env-file .env.local --host 127.0.0.1 --port 8000
```

In a second terminal, start Next.js from the repository root.

```powershell
cd web
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). See the [technical guide](docs/guide.md) for Streamlit, environment variables and offline routing.

</details>

### Demo accounts

All four synthetic local accounts use the public demo password `LezdeZheT-demo-2026!`.

| Role | Email | What to try |
| --- | --- | --- |
| Passenger | `passenger@demo.lezdezhet.test` | Compare routes, book a pass and cancel a trip |
| Driver | `driver@demo.lezdezhet.test` | Accept a standalone taxi request, mark arrival, start and finish the ride, and see today’s gross fares |
| Operator | `operator@demo.lezdezhet.test` | Change capacity, report delays and validate a pass on assigned departures |
| Admin | `admin@demo.lezdezhet.test` | Manage roles and grants, issue a simulated refund and inspect the audit log |

> [!TIP]
> Open a private browser window for the operator and keep the passenger window open. Report a delay on the passenger’s booked departure, then return to the passenger tab to see the update.

Keep the seeded demo on localhost. `LEZDEZHET_DEMO_SEED=0` disables provisioning on the backend. It does not remove existing accounts.

## Architecture

```mermaid
flowchart LR
    Web["Next.js · React · Tailwind"] --> API["FastAPI"]
    UI["Streamlit"] --> API
    API --> Plan["Routes and timetables"]
    API --> Pass["Booking and QR validation"]
    API --> Recovery["Disruption recovery"]
    Plan --> DB[("SQLite via SQLAlchemy")]
    Pass --> DB
    Recovery --> DB
    Plan -.-> Walk["OSRM or local estimate"]
    style Web fill:#603afa,color:#fff,stroke:#4c29db
    style API fill:#123761,color:#fff,stroke:#123761
    style DB fill:#08776c,color:#fff,stroke:#08776c
```

| Area | Start here |
| --- | --- |
| Web interface | [Journey planner](web/app/Planner.jsx) · [Station board](web/app/RailBoard.jsx) · [Trip updates](web/app/TripUpdates.jsx) |
| Routing | [City network](app/services/city.py) · [Timetables](app/services/timetable.py) · [Station transfers](app/services/connections.py) |
| Transactions | [Booking](app/services/booking.py) · [Recovery](app/services/disruption_engine.py) · [Audit](app/services/audit.py) |
| API and storage | [API routes](app/api.py) · [Models](app/models.py) · [Database setup](app/database.py) |
| Other clients | [Streamlit](app/main.py) · [Separate Expo prototype](mobile/README.md) |

Checkout verifies prices, capacity and connections in one transaction. Retries reuse the checkout reference. Each booked leg stores its own pickup time, so a delay can change an individual itinerary while preserving the published schedule.

## Verification

From the repository root after the local setup, run the Python suite, JavaScript tests and production build.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests
cd web
npm test
npm run build
```

The [browser smoke test](web/tests/browser.py) exercises registration, all three travel modes, QR passes, a delay and cancellation with a temporary database. See [verification instructions](docs/guide.md#verification) for prerequisites.

## Data and limits

- **Buses** · [Routes 7, 8, 14, 15, 16, 20, 22, 24, 27, 28, 40, 45, 46, 48, 51 and 51А](app/aktobe.json) use local stop patterns and estimated headways. Dashed spans in the web map indicate estimates between known points. Line 51 runs one way in this dataset. Line 51А is a loop. Both use community-provided stop sequences pending independent verification.
- **Taxi and rail** · Prices and availability are synthetic. Direct taxi bookings use local OSM roads when available. A detour factor covers missing paths and rail feeders. Select pickup and destination on the map, optionally save home in this browser and enter a building entrance. Rail times are reference snapshots.
- **Location** · Browser geolocation is opt-in. The countdown uses schedule data. Vehicles do not transmit GPS positions.
- **Accessibility** · Three interface languages, high contrast and semantic status updates are available. Manual screen-reader verification remains open.

[Data sources, attribution and routing assumptions](docs/guide.md)　·　[Tests](tests/)　·　[Back to top ↑](#lezdezhet)

## Sprint 3.0.6 · Карта Актобе

По умолчанию работает бесплатная локальная карта OpenStreetMap. Для демонстрации с [2GIS Raster Tiles API](https://docs.2gis.com/maps/others/rastertiles/overview) скопируйте параметры из `web/.env.example` в `web/.env.local`, задайте `MAP_PROVIDER=2gis` и укажите ключ в `DGIS_RASTER_KEY`. Перезапустите Next.js. Для Docker Compose задайте те же параметры в корневом `.env` и выполните `docker compose up -d --build web`.

Ключ остаётся на сервере Next.js. Без ключа или при `MAP_PROVIDER=local` запросов к 2GIS нет. Включённый сервер запрашивает тайлы видимой области Актобе по индексам z/x/y. Они расходуют квоту. Перед публичным запуском ограничьте доступ и частоту запросов к `/basemap/*`. Не публикуйте ключ или журналы внешних запросов.

Кнопка на карте переключает подложку. При ошибке загрузки остаётся локальная карта, повторить подключение можно вручную. Изменение не затрагивает поиск адресов, расчёт пути и демонстрационное движение транспорта.

## Sprint 3.0.7 · Поиск и избранное

В полях «Откуда» и «Куда» можно искать остановки, дома и организации, например «Абилкайыр Хана 10», «Анвар» или «универ Жубанов». Для автобуса и такси можно выбрать точку на карте. Откройте «Дом» или «Работа» и сохраните один из концов маршрута. Избранное хранится в этом браузере отдельно для гостя и каждого аккаунта. На общем устройстве удалите сохранённые места после теста.

Локальный каталог `app/places.json` содержит 2 953 места. Источник — [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Полнота и актуальность зависят от выгрузки. Точки зданий вычислены по координатам их контуров и могут отличаться от входа. Для пересборки из локальных выгрузок OSM API в формате `osm-*.json` запустите `python tools/build_places.py DIRECTORY` из корня проекта.

## Sprint 3.0.8 · Пешком до автобуса и после высадки

«Остановки рядом» показывает точность геолокации, до пяти ближайших остановок в радиусе 2 км и направления автобусов. При погрешности более 100 м уточните старт вручную. «Маршрут от меня» использует текущую точку и сохраняет выбранное место назначения.

При поиске от адреса или точки карты приложение уточняет пешие участки уже выбранного автобусного маршрута по локальной сети OpenStreetMap. Перед подбором рейса и покупкой учитывается ходьба со скоростью 75 м/мин. Синий пунктир и список шагов показывают примерное направление. Участки от точки до ближайшего узла сети могут идти по прямой до 60 м. Если связного пути нет, остаётся подписанная оценка расстояния без линии на карте. Проверяйте переходы и входы на месте.

## Sprint 3.0.9 · Заказ такси и карта пассажира

1. Пассажир выбирает «Такси», вводит оба адреса или ставит точки на карте. Можно указать подъезд и вход у финиша, выбрать тариф и подтвердить демооплату.
2. Во втором браузере водитель принимает заказ в «Моей смене». После принятия видны обе точки и входы. Для отправки координат водитель нажимает «Передавать геопозицию» и разрешает доступ в браузере. Нужен HTTPS или localhost.
3. Пассажир открывает «Мои билеты». В карточке заказа видны водитель, маршрут и последняя доступная GPS-позиция с точностью. Линия показывает путь поездки от подачи до финиша. При отсутствии GPS машина на этой карте не имитируется.
4. Водитель может отключить передачу или сменить статус заказа. Держите вкладку открытой. Запрос координат повторяется через 8 секунд после успешной отправки, открытые билеты обновляются каждые 5 секунд. Браузер может приостановить фоновые обновления.

В базе хранится последняя позиция, история движения не ведётся. Позиции старше 45 секунд скрываются. При штатной остановке передачи, отмене или завершении заказа координаты очищаются. При обрыве связи последняя запись может остаться в базе до очистки или завершения заказа. Для общих демонстрационных аккаунтов используйте только тестовые координаты и вымышленные адреса. Вызова внешней службы такси и реальных платежей нет.

## Sprint 3.1.0 · Установка на телефон

Откройте [LezdeZheT](https://lezdezhet-aktobe.onrender.com/) в обычной вкладке и нажмите «Установить». В Safari на iPhone или iPad используйте «Поделиться» → «На экран Домой». На Android можно воспользоваться меню Chrome. Если приложение уже запущено с главного экрана, кнопка установки скрывается.

Поиск, оформление билетов и GPS водителя требуют подключения к серверу. При потере сети после первого успешного запуска доступна страница с кнопкой повтора. Service worker сохраняет только эту страницу. В демоверсии используйте вымышленные адреса и тестовые аккаунты.

Для проверки соберите и запустите production-версию web с локальным API, затем выполните `python web/tests/mobile.py msedge firefox webkit chromium` с установленными браузерами Playwright. Базовый адрес задаёт переменная `WEB_URL` (по умолчанию http://127.0.0.1:3000). Тест использует временные профили и тестовую точку возле вокзала.

## Sprint 3.1.1 · PostgreSQL и синхронизация

Если переменная окружения `DATABASE_URL` отсутствует, приложение использует локальную SQLite. Для Render задайте строку подключения Neon в настройках серверного окружения. Используйте Pooled connection с TLS, сеть в том же регионе и отдельную базу для демо. Не помещайте строку в Git, браузер или переменные NEXT_PUBLIC. При ошибке PostgreSQL запуск завершается без переключения на пустую SQLite.

В новом пустом проекте схема и демоданные появятся при запуске. Для переноса существующих данных **до первого запуска** остановите запись и подготовьте согласованный снимок SQLite. С настроенным целевым `DATABASE_URL` запустите из корня `python -m tools.migrate_sqlite PATH_TO_SNAPSHOT`. Импорт требует пустой схемы, сохраняет идентификаторы, хеши паролей, историю, билеты и QR. Активные сеансы и GPS водителей не переносятся. Не используйте рабочие данные пассажиров в публичной демонстрации.

После входа в личный аккаунт «Дом» и «Работа» сохраняются на сервере и обновляются при входе или возврате к вкладке. Гости и общие демо-аккаунты хранят места только в браузере. Прежние локальные адреса автоматически в облако не отправляются. Демо-роли имеют общедоступные пароли, поэтому используйте вымышленные данные.

Проверка на временной локальной PostgreSQL требует отдельного тестового пакета pgserver. Запустите `python -m pytest tests -q` и `python tests/postgres_smoke.py` с каталогами проекта и tests в PYTHONPATH.

## Sprint 3.1.3 · Личный профиль и вход

В личном профиле можно изменить имя, выбрать аватар, проверить срок действия сеансов по времени Актобе и завершить остальные сеансы. Общие демо-аккаунты исключены из редактирования и восстановления.

Для Google Identity Services задайте на сервере `GOOGLE_CLIENT_ID` веб-клиента с разрешённым JavaScript origin `https://lezdezhet-aktobe.onrender.com`. Для локальной разработки добавьте `http://localhost:3000`. Google-вход создаёт пассажира. Совпадение адреса существующего аккаунта не даёт доступа к нему.

Пока почтовый сервис не настроен, подтверждение и сброс пароля скрыты. Для Resend нужны серверные `RESEND_API_KEY` и `MAIL_FROM`. Одноразовые коды действуют 15 минут. После сброса пароля все сеансы завершаются.

## Sprint 3.1.4 · Подача такси и GPS

После принятия заказа водитель включает «Передавать геопозицию». Пассажир открывает «Мои билеты». Обе карты получают одну позицию, её точность и расчётное время. Синий маршрут ведёт к месту подачи, оранжевый показывает саму поездку. Когда водитель отмечает прибытие, время подачи исчезает. После начала поездки появляется оценка времени до пункта назначения.

- Координаты передаются при движении с интервалом не менее 3 секунд. При остановке браузер запрашивает свежую точку каждые 12 секунд. Открытые карты активного заказа опрашивают сервер раз в 3 секунды. При блокировке телефона браузер может приостановить передачу.
- Время рассчитывается по локальной дорожной сети Актобе при средней скорости 30 км/ч без учёта пробок. Вне покрытия используется расстояние по прямой с коэффициентом 1,3 и пунктирная линия. В пределах 50 м отображается «Рядом».
- При погрешности более 150 м оценка скрыта. Точки старше 45 секунд исключаются из ответа. Остановка передачи, отмена или завершение поездки очищают координаты на сервере при успешном запросе.
- Для проверки на общих демо-аккаунтах используйте только тестовые координаты. Автоматический сценарий в `web/tests/browser.py` сравнивает время подачи до и после движения машины в двух окнах Edge на временной базе.

## Sprint 3.1.5 · Центр уведомлений

Колокольчик доступен пассажирам и водителям после входа. Нажмите сообщение, чтобы отметить его прочитанным и перейти к билетам или на экран смены. Кнопка «Прочитать показанные» действует только на открытую страницу. История разбита на страницы по 30 записей, время указано для Актобе.

- Пассажир видит подтверждение брони, принятие заказа, приближение и прибытие машины, начало и конец поездки, задержки, перенос подачи, отмены и сумму имитационного возврата. Приближение отмечается один раз при расстоянии по прямой до 500 метров и погрешности GPS не более 100 метров.
- Водитель получает новые заявки, изменения подачи и отмены назначенного заказа. История заявок сохраняется, актуальная доступность проверяется на экране смены.
- Напоминание о пересадке появляется за пять минут до отправления следующего участка, если при бронировании до него оставалось больше пяти минут. После изменения расписания будущие напоминания пересчитываются.
- Пока вкладка видима, приложение обновляет уведомления каждые четыре секунды. При возврате во вкладку и восстановлении сети выполняется внеочередная проверка. При закрытом браузере системные Push не отправляются.
- Таблица `notifications` создаётся через `init_db()`. В Neon хранятся события и время прочтения без координат, QR-кодов и адресов. История начинается с момента запуска обновлённого сервера. На общих демо-аккаунтах все участники одного аккаунта видят одну историю.

## Sprint 3.1.6 · Рейтинг водителей

После завершения отдельного заказа такси откройте «Мои билеты», выберите от 1 до 5 звёзд и нажмите «Отправить оценку». Текст отзыва необязателен, до 500 символов. Оценку можно отправить один раз. Не указывайте в тексте адреса, телефоны и другие личные сведения.

Пассажир видит средний балл и число оценок назначенного водителя. В разделе «Моя смена» водитель видит среднее по всем своим оценкам и десять последних оценок с комментариями без имени пассажира. Общие демо-аккаунты имеют общую историю. Рейтинг не подтверждает проверку водителя для перевозки детей.

## Социальные функции и доступность

В комбинированном поиске есть настройки «Тяжёлый багаж» и «Больше времени на переход». В шапке приложения доступны контрастный режим и три языка. При восстановлении пересадки после задержки дополнительная плата не взимается.

В Sprint 3.1.7 пассажир выбирает тариф в поиске. При базовой цене 80 ₸ за автобусный участок обычный билет стоит 80 ₸, студенческий — 40 ₸ (−50%), социальный — 0 ₸ (−100%). Скидка применяется отдельно к каждому автобусу. Цена такси и поезда сохраняется. Сервер проверяет сумму, записывает экономию в билет и рассчитывает возврат от оплаченной суммы.

Это демонстрационные условия. С версии 3.1.8 льготный билет можно оформить только после одобрения администратором. Даже при нулевой сумме нужно оформить QR-билет.

#### Sprint 3.1.8 · Как проверить льготу

1. В профиле пассажира откройте «Льготы на автобус», выберите вид льготы и нажмите «Подать заявку».
2. В другом браузере под администратором откройте «Администратор» → «Заявки и льготы». Сверьте имя, почту и тип заявки, одобрите на 365 дней или отклоните. Действующую льготу можно отозвать.
3. Нажмите «Обновить статус» в профиле пассажира или дождитесь автоматической проверки (30 секунд). Одобренный тариф применяется автоматически. Можно выбрать обычный тариф.
4. После отказа, отзыва или окончания срока можно подать новую заявку. При покупке сервер повторно проверяет льготу. Уже выданные билеты сохраняют исходную сумму. Решения записываются в журнал аудита.

Используйте только вымышленные данные. Документы не загружаются. Для демонстрации доступны общие учётные записи администратора.

#### Sprint 3.1.9 · «Автоняня» в деморежиме

1. Администратор выбирает аккаунт водителя и нажимает «Выдать допуск» после ручной проверки. Допуск по умолчанию отсутствует. Выдача и отзыв фиксируются в журнале.
2. В разделе «Такси» пассажир указывает две точки и отмечает «Автоняня». Действует выбранный тариф без доплаты. Уведомления получают только допущенные водители. Сервер повторно проверяет допуск при принятии заказа.
3. Заказчик смотрит статус и карту в «Моих билетах». Текущие координаты доступны, когда водитель делится GPS. Водитель может завершить принятую поездку до отзыва допуска.

Используйте только тестовые поездки. Общие демо-аккаунты и ручное решение администратора не обеспечивают проверку личности, квалификации водителя или прав заказчика на сопровождение ребёнка. Не вводите данные детей или реальные домашние адреса.

#### Sprint 3.2.0 · Каршеринг и цифровой ключ

В «Моих билетах» пассажир открывает «Каршеринг», выбирает доступный автомобиль и подтверждает демо-аренду кнопкой с ценой. В демопарке три машины. Тариф 1 200 ₸ за один час с момента оформления. До первого открытия доступна отмена с полным возвратом.

Цифровой ключ находится в билете. Сервер проверяет владельца, код билета, срок и состояние аренды. Нажмите «Открыть авто», затем «Закрыть авто» и «Завершить аренду». После завершения, отмены или окончания часа автомобиль доступен для новой аренды, а прежний ключ недействителен. Действия с ключом записываются в журнал без его значения.

Демонстрация работает без подключения к замкам автомобилей и без реальных платежей. Возврат на исходную парковку моделируется без проверки GPS.

В исходной спецификации F29JL Group 10 на страницах PDF 5, 6 и 18 следующие требования входят в M5 (спринты 5–7 исходного плана). В таблице указаны оставшиеся задачи.

| Требование | Что осталось сделать |
| --- | --- |
| F-REQ-PASS-11 | Проверка реальных документов. В демо решение принимает администратор вручную. |
| F-REQ-PASS-12 | «Автоняня» доступна в демо. Проверка реальных документов водителя остаётся вне приложения. |
| F-REQ-PASS-13 | Демо-ключ встроен в единый билет SJP. Подключение к реальным автомобилям не предусмотрено. |
