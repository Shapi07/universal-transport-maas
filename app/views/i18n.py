"""Translations for the passenger portal and its shared account screens."""

import streamlit as st

LANGUAGES = {"kk": "KZ · Қазақша", "ru": "RU · Русский", "en": "EN · English"}

# English is the source text. Each entry contains Kazakh and Russian.
MESSAGES = {
    "Aktobe": ("Ақтөбе", "Актобе"),
    "One pass for your journey": ("Сапарыңызға бір билет", "Один билет на всю поездку"),
    "Plan trips across bus, rail and taxi.": ("Автобус, пойыз және таксимен сапар жоспарлаңыз.", "Планируйте поездки на автобусе, поезде и такси."),
    "Your account": ("Жеке кабинет", "Ваш аккаунт"),
    "Sign in": ("Кіру", "Войти"),
    "Register": ("Тіркелу", "Регистрация"),
    "Email": ("Электрондық пошта", "Электронная почта"),
    "Password": ("Құпиясөз", "Пароль"),
    "Name": ("Аты", "Имя"),
    "Use at least 12 characters.": ("Кемінде 12 таңба қолданыңыз.", "Используйте не менее 12 символов."),
    "Create passenger account": ("Жолаушы аккаунтын ашу", "Создать аккаунт пассажира"),
    "Invalid email or password, or account suspended.": ("Пошта немесе құпиясөз қате, не аккаунт бұғатталған.", "Неверная почта или пароль, либо аккаунт заблокирован."),
    "Passenger account created. Sign in to continue.": ("Жолаушы аккаунты ашылды. Жалғастыру үшін кіріңіз.", "Аккаунт пассажира создан. Войдите, чтобы продолжить."),
    "Your session ended. Sign in again to continue.": ("Сеанс аяқталды. Жалғастыру үшін қайта кіріңіз.", "Сеанс завершён. Войдите снова, чтобы продолжить."),
    "Sign out": ("Шығу", "Выйти"),
    "PASSENGER": ("ЖОЛАУШЫ", "ПАССАЖИР"),
    "OPERATOR": ("ОПЕРАТОР", "ОПЕРАТОР"),
    "ADMIN": ("ӘКІМШІ", "АДМИНИСТРАТОР"),
    "Plan your journey": ("Сапарыңызды жоспарлаңыз", "Спланируйте поездку"),
    "Compare routes and book one pass for the whole trip.": ("Бағыттарды салыстырып, бүкіл сапарға бір билет алыңыз.", "Сравните маршруты и оформите один билет на всю поездку."),
    "Supported transport modes": ("Қолжетімді көлік түрлері", "Доступные виды транспорта"),
    "Bus": ("Автобус", "Автобус"),
    "Rail": ("Пойыз", "Поезд"),
    "Train": ("Пойыз", "Поезд"),
    "Taxi": ("Такси", "Такси"),
    "Trip planner": ("Сапарды жоспарлау", "Планирование поездки"),
    "My passes": ("Билеттерім", "Мои билеты"),
    "Find a route": ("Бағыт іздеу", "Поиск маршрута"),
    "From": ("Қайдан", "Откуда"),
    "To": ("Қайда", "Куда"),
    "Include taxi": ("Таксиді қосу", "Включить такси"),
    "Maximum transfers": ("Ауысып міну шегі", "Максимум пересадок"),
    "Walking and luggage options": ("Жаяу жүру және жүк", "Пешая часть и багаж"),
    "Heavy luggage": ("Ауыр жүк", "Тяжёлый багаж"),
    "Allow more walking time": ("Жаяу жүруге көбірек уақыт бөлу", "Увеличить время на пешую пересадку"),
    "Add at least two stops to the timetable to search for trips.": ("Іздеу үшін кестеге кемінде екі аялдама қосыңыз.", "Для поиска добавьте в расписание хотя бы две остановки."),
    "Select different stops for departure and arrival.": ("Жөнелу және келу аялдамалары әртүрлі болуы керек.", "Выберите разные остановки отправления и прибытия."),
    "No routes match these stops and transfer options.": ("Осы аялдамалар мен шарттарға сай бағыт табылмады.", "По этим остановкам и условиям маршрутов нет."),
    "Available routes": ("Қолжетімді бағыттар", "Доступные маршруты"),
    "Select a route": ("Бағытты таңдаңыз", "Выберите маршрут"),
    "Journey details": ("Сапар мәліметтері", "Детали поездки"),
    "{minutes} min": ("{minutes} мин", "{minutes} мин"),
    "{count} transfer": ("{count} ауысып міну", "{count} пересадка"),
    "{count} transfers": ("{count} ауысып міну", "Пересадок: {count}"),
    "Transfer: {available} min available, {needed} min needed": ("Ауысып міну: {available} мин бар, {needed} мин қажет", "Пересадка: {available} мин доступно, {needed} мин нужно"),
    "timetable estimate": ("кесте бойынша", "оценка по расписанию"),
    "distance estimate": ("қашықтық бойынша", "оценка по расстоянию"),
    "Book trip": ("Сапарды брондау", "Забронировать поездку"),
    "Confirm booking": ("Брондауды растау", "Подтверждение бронирования"),
    "Total: {amount} for one passenger.": ("Бір жолаушыға барлығы: {amount}.", "Итого для одного пассажира: {amount}."),
    "Simulated payment. No card details required.": ("Төлем имитациясы. Карта деректері қажет емес.", "Имитация оплаты. Данные карты не нужны."),
    "Confirm simulated payment": ("Сынақ төлемін растау", "Подтвердить тестовую оплату"),
    "Back to route": ("Бағытқа қайту", "Вернуться к маршруту"),
    "Trip booked. Your QR is in My passes. Reference: {reference}.": ("Сапар брондалды. QR-код «Билеттерім» бөлімінде. Нөмірі: {reference}.", "Поездка забронирована. QR-код в разделе «Мои билеты». Номер: {reference}."),
    "Single Journey Passes": ("Бірыңғай жол жүру билеттері", "Единые билеты"),
    "Your confirmed trips will appear here.": ("Расталған сапарлар осында көрсетіледі.", "Здесь появятся подтверждённые поездки."),
    "Confirmed": ("Расталды", "Подтверждён"),
    "Rescheduled": ("Уақыты өзгертілді", "Перенесён"),
    "Cancelled": ("Күші жойылды", "Отменён"),
    "Completed": ("Аяқталды", "Завершён"),
    "Simulated payment: {amount}": ("Сынақ төлемі: {amount}", "Тестовая оплата: {amount}"),
    "Simulated refund: {amount}": ("Сынақ қайтарымы: {amount}", "Тестовый возврат: {amount}"),
    "Your connecting schedule was adjusted without a rebooking fee.": ("Ауысып міну уақыты қосымша ақысыз өзгертілді.", "Пересадку перенесли без доплаты."),
    "Single Journey Pass QR code": ("Бірыңғай билеттің QR-коды", "QR-код единого билета"),
    "Pass code": ("Билет коды", "Код билета"),
    "Cancel booking": ("Брондаудан бас тарту", "Отмена бронирования"),
    "Refunds are simulated. Your refund depends on time before departure.": ("Қайтарым имитацияланады. Сома жөнелуге дейінгі уақытқа байланысты.", "Возврат имитируется. Сумма зависит от времени до отправления."),
    "Confirm cancellation": ("Бас тартуды растау", "Подтвердить отмену"),
    "Booking cancelled. Simulated refund: {amount}.": ("Брондау жойылды. Сынақ қайтарымы: {amount}.", "Бронь отменена. Тестовый возврат: {amount}."),
    "Enter a name of up to 100 characters.": ("100 таңбаға дейінгі атты енгізіңіз.", "Введите имя длиной до 100 символов."),
    "Enter a valid email address.": ("Дұрыс электрондық пошта мекенжайын енгізіңіз.", "Введите корректный адрес электронной почты."),
    "Use a password from 12 to 128 characters.": ("12–128 таңбалы құпиясөзді қолданыңыз.", "Используйте пароль длиной от 12 до 128 символов."),
    "An account with this email already exists.": ("Бұл поштаға аккаунт тіркелген.", "Аккаунт с такой почтой уже существует."),
    "A selected segment is unavailable.": ("Таңдалған сапар бөлігі қолжетімсіз.", "Один из выбранных участков недоступен."),
    "The itinerary no longer has a valid connection.": ("Бұл бағытта ауысып мінуге уақыт жетпейді.", "В этом маршруте больше нет подходящей пересадки."),
    "The fare changed. Select the route again to review the new price.": ("Баға өзгерді. Жаңа бағаны көру үшін бағытты қайта таңдаңыз.", "Тариф изменился. Выберите маршрут заново, чтобы увидеть новую цену."),
    "No seats available on {segment}.": ("{segment} рейсінде бос орын жоқ.", "На рейсе {segment} нет свободных мест."),
    "Booking not found.": ("Брондау табылмады.", "Бронь не найдена."),
    "Only upcoming bookings can be cancelled.": ("Тек алдағы сапардан бас тартуға болады.", "Отменить можно только предстоящую поездку."),
    "Central Market": ("Орталық базар", "Центральный рынок"),
    "Aktobe Station": ("Ақтөбе вокзалы", "Вокзал Актобе"),
    "Aktobe-2": ("Ақтөбе-2", "Актобе-2"),
    "11th Microdistrict": ("11-шағынаудан", "11-й микрорайон"),
    "Batys-2": ("Батыс-2", "Батыс-2"),
    "Abulkhair Khan Avenue": ("Әбілқайыр хан даңғылы", "Проспект Абилкайыр хана"),
    "Aktobe Airport": ("Ақтөбе әуежайы", "Аэропорт Актобе"),
    "Demo bus to Aktobe Station": ("Вокзалға сынақ автобусы", "Тестовый автобус до вокзала"),
    "Demo suburban rail KZ-R2": ("KZ-R2 сынақ пойызы", "Тестовый пригородный поезд KZ-R2"),
    "Demo taxi to 11th Microdistrict": ("11-шағынауданға сынақ таксиі", "Тестовое такси до 11-го микрорайона"),
    "Demo bus from Batys-2": ("Батыс-2-ден сынақ автобусы", "Тестовый автобус из Батыс-2"),
    "Demo bus to Abulkhair Khan Avenue": ("Әбілқайыр хан даңғылына сынақ автобусы", "Тестовый автобус до проспекта Абилкайыр хана"),
    "Demo taxi to Aktobe Airport": ("Әуежайға сынақ таксиі", "Тестовое такси до аэропорта"),
    "Aktobe Bus Demo": ("Ақтөбе автобус демосы", "Демо-автобус Актобе"),
    "Aktobe Rail Demo": ("Ақтөбе теміржол демосы", "Демо-поезд Актобе"),
    "Aktobe Taxi Demo": ("Ақтөбе такси демосы", "Демо-такси Актобе"),
    "Read route aloud": ("Бағытты дауыстап оқу", "Озвучить маршрут"),
    "Read ticket aloud": ("Билетті дауыстап оқу", "Озвучить билет"),
    "Stop reading": ("Оқуды тоқтату", "Остановить"),
    "This browser does not support speech playback.": ("Бұл браузер мәтінді дауыстап оқуды қолдамайды.", "Этот браузер не поддерживает озвучивание."),
    "No voice for this language is available. Add one in your device or browser settings.": (
        "Бұл тіл үшін дауыс қолжетімсіз. Оны құрылғының немесе браузердің баптауларында қосыңыз.",
        "Для этого языка нет доступного голоса. Добавьте его в настройках устройства или браузера.",
    ),
    "Speech playback failed. Try another browser or device voice.": (
        "Мәтінді оқу мүмкін болмады. Басқа браузерді немесе дауысты таңдаңыз.",
        "Не удалось озвучить текст. Попробуйте другой браузер или голос.",
    ),
    "{mode}. Depart at {departure} from {origin}. Arrive at {arrival} at {destination}.": (
        "{mode}. Жөнелу уақыты {departure}, аялдама: {origin}. Келу уақыты {arrival}, аялдама: {destination}.",
        "{mode}. Отправление в {departure}, остановка: {origin}. Прибытие в {arrival}, остановка: {destination}.",
    ),
    "Journey time: {minutes} minutes.": ("Сапар ұзақтығы: {minutes} минут.", "Время в пути: {minutes} минут."),
    "Total fare: {amount}.": ("Жалпы жол ақысы: {amount}.", "Общая стоимость: {amount}."),
    "Ticket status: {status}.": ("Билет мәртебесі: {status}.", "Статус билета: {status}."),
    "Itinerary": ("Сапар бағыты", "Маршрут поездки"),
}


MESSAGES.update({
    "0 KZT — no rebooking penalty": ("0 KZT — қайта брондау айыппұлы жоқ", "0 KZT — без штрафа за перебронирование"),
    "Missed connection: assistance required. No replacement is confirmed yet.":
        ("Ауысып отыру мүмкін болмады: көмек қажет. Балама рейс әлі расталмады.",
         "Пересадка пропущена: требуется помощь. Замена пока не подтверждена."),
    "Missed Connection": ("Ауысып отыру мүмкін болмады", "Пересадка пропущена"),
    "Delayed": ("Кешігуде", "Задержан"),
})


MESSAGES.update({
    "Departure date": ("Жөнелу күні", "Дата отправления"),
    "Depart after": ("Осы уақыттан кейін", "Отправление после"),
    "Sort routes": ("Бағыттарды сұрыптау", "Сортировка маршрутов"),
    "Shortest journey": ("Ең қысқа сапар", "Меньше времени в пути"),
    "Lowest fare": ("Ең арзан", "Дешевле"),
    "Earliest departure": ("Ең ерте жөнелу", "Раньше отправление"),
    "High contrast": ("Жоғары контраст", "Высокая контрастность"),
    "Times are shown in Aktobe time (UTC+5).": ("Уақыт Ақтөбе уақытымен көрсетілген (UTC+5).", "Время указано по Актобе (UTC+5)."),
    "These options increase the minimum time needed for transfers.": ("Бұл параметрлер ауысып отыруға қажетті уақытты ұзартады.", "Эти настройки увеличивают необходимое время на пересадку."),
    "Transfer at {stop}: {available} min available, {needed} min needed": ("{stop}: ауысып отыруға {available} минут бар, {needed} минут қажет", "Пересадка: {stop}. Доступно {available} мин, необходимо {needed} мин"),
    "Routes found: {count}": ("Табылған бағыттар: {count}", "Найдено маршрутов: {count}"),
})


def tr(message: str, **values) -> str:
    language = st.session_state.get("language", "en")
    translation = MESSAGES.get(message)
    if translation is not None and language in ("kk", "ru"):
        message = translation[0 if language == "kk" else 1]
    return message.format(**values) if values else message


def money(amount: float) -> str:
    if st.session_state.get("language", "en") == "en":
        return f"{amount:,.2f} KZT"
    formatted = f"{amount:,.2f}".replace(",", " ").replace(".", ",")
    return f"{formatted} ₸"


def booking_error(error: ValueError) -> str:
    message = str(error)
    if message.startswith("No seats available on ") and message.endswith("."):
        return tr("No seats available on {segment}.", segment=message[len("No seats available on "):-1])
    return tr(message)

MESSAGES.update({
    "No Extra Fee (0 KZT)": ("Қосымша ақы жоқ (0 KZT)", "Без доплаты (0 KZT)"),
    "Cancel trip and return full simulated fare": (
        "Сапардан бас тарту және толық сынақ төлемін қайтару",
        "Отменить поездку и вернуть полную тестовую стоимость",
    ),
    "Boarding times": ("Отырғызу уақыты", "Время посадки"),
    "Previous pickup time": ("Бұрынғы уақыт", "Прежнее время"),
    "Single Journey Pass QR code for {ref}, status {status}": (
        "{ref} бірыңғай билетінің QR-коды, мәртебесі: {status}",
        "QR-код единого билета {ref}, статус: {status}",
    ),
    "Disruption update": ("Кестедегі өзгеріс", "Обновление расписания"),
    "2GIS": ("2GIS", "2GIS"),
    "OSRM": ("OSRM", "OSRM"),
})

MESSAGES.update({
    "Aktobe buses": ("Ақтөбе автобустары", "Автобусы Актобе"),
    "Demo trips": ("Демо сапарлар", "Демопоездки"),
    "Route diagrams only. Times, platforms and fares are not verified.": (
        "Тек бағыт сызбалары. Кесте, отырғызу орындары мен тарифтер расталмаған.",
        "Только схемы маршрутов. Расписание, места посадки и тарифы не подтверждены."),
    "Estimated fare per journey": ("Сапардың болжамды құны", "Ориентировочная стоимость поездки"),
    "Change buses at {stop}": ("{stop} аялдамасында ауысып отырыңыз", "Пересадка на остановке {stop}"),
    "Fare estimate source": ("Баға дереккөзі", "Источник оценки тарифа"),
})

MESSAGES.update({
    "Transfer": ("Ауысып міну", "Пересадка"),
    "Bus map": ("Автобус картасы", "Карта автобусов"),
    "Your journey": ("Сапарыңыз", "Ваша поездка"),
    "Terminal landmark": ("Әуежай терминалы", "Ориентир — терминал"),
    "Lines are schematic. Orange marks transfers. Airport marker is the terminal.": (
        "Сызықтар шартты. Қызғылт сары түс — ауысу. Әуежай белгісі терминалды көрсетеді.",
        "Линии схематичны. Оранжевым отмечены пересадки. В аэропорту показан терминал."),
    "Stops without coordinates": ("Координаттары жоқ аялдамалар", "Остановки без координат"),
    "Map points and sources": ("Карта нүктелері мен дереккөздер", "Точки на карте и источники"),
})

MESSAGES.update({
    "Estimated road paths. Orange shows transfers and walking.": (
        "Жол бойындағы болжамды бағыт. Ауысу мен жаяу жол қызғылт сары түспен берілген.",
        "Пути по дорогам расчётные. Оранжевым отмечены пересадки и пешие участки."),
    "Full journey": ("Толық сапар", "Вся поездка"),
    "Map view": ("Карта көрінісі", "Масштаб карты"),
    "Gaps indicate missing paths.": ("Үзілістер — жолы белгісіз бөліктер.", "Разрывы линии означают, что путь неизвестен."),
    "Approximate location": ("Шамамен орналасқан жері", "Примерное расположение"),
    "Walking path unknown. Check the boarding side.": (
        "Жаяу жол белгісіз. Мінетін жағын тексеріңіз.", "Пеший путь неизвестен. Уточните сторону посадки."),
    "Same mapped stop. Check the boarding side.": (
        "Картадағы нүкте бірдей. Мінетін жағын тексеріңіз.", "Точки на карте совпадают. Уточните сторону посадки."),
    "Estimated walk: {meters} m · {minutes} min": (
        "Жаяу шамамен {meters} м · {minutes} мин", "Пешком примерно {meters} м · {minutes} мин"),
})

MESSAGES.update({
    "Stop": ("Аялдама", "Остановка"),
    "Address": ("Мекенжай", "Адрес"),
    "My location": ("Менің орным", "Моё местоположение"),
    "Departure type": ("Қайдан", "Откуда ехать"),
    "Arrival type": ("Қайда", "Куда ехать"),
    "Street and house number": ("Көше және үй нөмірі", "Улица и номер дома"),
    "Address not found. Try another spelling or a stop.": ("Мекенжай табылмады. Басқаша жазыңыз немесе аялдама таңдаңыз.", "Адрес не найден. Попробуйте другое написание или выберите остановку."),
    "Choose address": ("Мекенжайды таңдаңыз", "Выберите адрес"),
    "One-time location for this search. Switch to Stop to clear it.": ("Орныңыз іздеу үшін бір рет анықталады. Өшіру үшін «Аялдама» тармағына ауысыңыз.", "Координаты запрашиваются один раз для поиска. Выберите «Остановка», чтобы убрать их."),
    "Use my location": ("Орнымды анықтау", "Определить моё местоположение"),
    "Locating…": ("Орныңыз анықталуда…", "Определяем местоположение…"),
    "Location unavailable. Allow access on HTTPS or localhost, or use an address.": ("Орныңыз анықталмады. HTTPS не localhost арқылы рұқсат беріңіз немесе мекенжай енгізіңіз.", "Местоположение недоступно. Разрешите доступ через HTTPS или localhost либо введите адрес."),
    "Outside Aktobe. Choose an address or stop.": ("Ақтөбеден тыс жер. Мекенжайды немесе аялдаманы таңдаңыз.", "Вы за пределами Актобе. Выберите адрес или остановку."),
    "Location accuracy ±{m} m": ("Дәлдігі ±{m} м", "Точность ±{m} м"),
    "Fastest": ("Ең жылдам", "Самый быстрый"),
    "Cheapest": ("Ең арзан", "Самый дешёвый"),
    "Fewest transfers, then least walking": ("Ең ыңғайлы · аз ауысу, аз жаяу жүру", "Самый удобный · меньше пересадок, затем ходьбы"),
    "Route priority": ("Бағытты таңдау", "Выбор маршрута"),
    "Nearby departure stops": ("Жақын міну аялдамалары", "Ближайшие остановки отправления"),
    "Nearby arrival stops": ("Жақын түсу аялдамалары", "Ближайшие остановки прибытия"),
    "No mapped stops within 2 km.": ("2 км ішінде аялдама табылмады.", "В радиусе 2 км нет известных остановок."),
    "{name} · {m} m straight-line": ("{name} · тікелей {m} м", "{name} · {m} м по прямой"),
    "≈ {total} min · Ride {ride} · Walk {walk} · Wait {wait}": ("≈ {total} мин · Автобуста {ride} · Жаяу {walk} · Күту {wait}", "≈ {total} мин · В автобусе {ride} · Пешком {walk} · Ожидание {wait}"),
    "Walk to {first} ≈ {a} m · From {last} ≈ {b} m": ("{first} аялдамасына дейін ≈ {a} м · {last} аялдамасынан ≈ {b} м", "До остановки «{first}» ≈ {a} м · От остановки «{last}» ≈ {b} м"),
    "Estimates only. Wait 5 min per bus, unknown transfers 5 min. No live timetable.": ("Болжам. Әр автобусты күтуге 5 мин, белгісіз ауысуға 5 мин. Нақты кесте жоқ.", "Расчёт без онлайн-расписания. На ожидание каждого автобуса и на переход неизвестной длины заложено по 5 минут."),
})

MESSAGES.update({
    "Estimated departures · Aktobe time": ("Болжамды жөнелту · Ақтөбе уақыты", "Расчётные отправления · Время Актобе"),
    "Demo timetable, not live tracking. Allow at least 10 minutes between buses.": ("Демо кесте. Автобустар арасында кемінде 10 минут қарастырылған.", "Деморасписание без GPS. На пересадку заложено минимум 10 минут."),
    "No connecting departures found.": ("Үйлесімді рейстер табылмады.", "Нет подходящих отправлений с пересадкой."),
    "Board first bus": ("Бірінші автобусқа отыру", "Посадка в первый автобус"),
    "Estimated arrival at destination: {time}": ("Межелі жерге келу шамамен {time}", "Прибытие к месту назначения примерно в {time}"),
    "Demo QR only. Not valid for travel or real payment.": ("Демо QR. Жол жүруге және нақты төлемге жарамсыз.", "Демо-QR. Не даёт права на проезд. Деньги не списываются."),
    "Simulate payment and get QR · {fare}": ("Сынақ төлемі және QR алу · {fare}", "Имитировать оплату и получить QR · {fare}"),
    "Booking unavailable. Refresh the schedule and check the fare.": ("Брондау қолжетімсіз. Кестені жаңартып, тарифті тексеріңіз.", "Бронь недоступна. Обновите расписание и проверьте тариф."),
    "Refresh departures": ("Рейстерді жаңарту", "Обновить отправления"),
    "All bus schedules and upcoming arrivals": ("Автобус кестесі және келесі рейстер", "Расписания автобусов и ближайшие прибытия"),
    "Daily service estimates. Terminals may differ from the directory.": ("Күнделікті болжам. Соңғы аялдамалар анықтамалықтан өзгеше болуы мүмкін.", "Ежедневное расчётное расписание. Конечные могут отличаться от справочника."),
    "Bus number": ("Автобус нөмірі", "Номер автобуса"),
    "First {first} · Last {last} · Every {low}–{high} min · Model {interval} min": ("Алғашқы {first} · Соңғы {last} · Аралық {low}–{high} мин · Есепте {interval} мин", "Первый {first} · Последний {last} · Интервал {low}–{high} мин · В расчёте {interval} мин"),
    "Next three estimated arrivals · Aktobe time": ("Келесі үш болжамды рейс · Ақтөбе уақыты", "Три ближайших расчётных прибытия · Время Актобе"),
    "Route comparison before choosing a departure": ("Рейсті таңдау алдындағы бағалау", "Предварительная оценка для сравнения маршрутов"),
    "Simulated refund · 100% at 24h or more, 50% at 2–24h, 0% under 2h.": ("Сынақ қайтарымы · 24 сағаттан бастап 100%, 2–24 сағат 50%, 2 сағаттан аз 0%.", "Демовозврат · от 24 ч — 100%, от 2 до 24 ч — 50%, менее 2 ч — 0%."),
})
