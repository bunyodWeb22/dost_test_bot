# Har qator: savol|to'g'ri javob|xato|xato|xato
BANK = {cat: [x for x in text.strip().split("\n")] for cat, text in {
"umumiy": """
Bir yilda necha oy bor?|12|10|11|13
Kamalakda nechta asosiy rang bor?|7|5|6|8
Suvning kimyoviy formulasi qaysi?|H₂O|CO₂|O₂|NaCl
Quyosh tizimidagi eng katta sayyora qaysi?|Yupiter|Saturn|Yer|Neptun
Odam tanasidagi eng katta a’zo qaysi?|Teri|Jigar|O‘pka|Miya
Eng katta sutemizuvchi qaysi?|Ko‘k kit|Fil|Jirafa|Oq akula
Bir soatda necha soniya bor?|3600|600|1440|6000
Oltinning kimyoviy belgisi qaysi?|Au|Ag|Fe|Cu
Asalni qaysi hasharot yasaydi?|Asalari|Chumoli|Kapalak|Ninachi
O‘simliklar havodan qaysi gazni oladi?|Karbonat angidrid|Kislorod|Vodorod|Geliy
Kompyuterning “miyasi” nima?|Protsessor|Monitor|Klaviatura|Printer
Qizil sayyora deb qaysi sayyora ataladi?|Mars|Venera|Merkuriy|Uran
""",
"tarix": """
Amir Temur qaysi yilda tug‘ilgan?|1336|1405|1221|1441
O‘zbekiston mustaqilligi qaysi yilda e’lon qilingan?|1991|1989|1992|1995
Alisher Navoiy qaysi shaharda tug‘ilgan?|Hirot|Samarqand|Buxoro|Xiva
Mirzo Ulug‘bek rasadxonasi qaysi shaharda?|Samarqand|Buxoro|Toshkent|Termiz
Bobur qaysi davlatga asos solgan?|Boburiylar saltanati|Usmonlilar davlati|Safaviylar davlati|Somoniylar davlati
Ikkinchi jahon urushi qaysi yilda tugagan?|1945|1941|1939|1950
Birinchi jahon urushi qaysi yilda boshlangan?|1914|1918|1905|1939
Kosmosga uchgan birinchi inson kim?|Yuriy Gagarin|Nil Armstrong|German Titov|Valentina Tereshkova
Oyga birinchi qadam qo‘ygan inson kim?|Nil Armstrong|Yuriy Gagarin|Baz Oldrin|Jon Glenn
Xeops ehromi qaysi mamlakatda?|Misr|Iroq|Meksika|Gretsiya
Jaloliddin Manguberdi kimlarga qarshi kurashgan?|Mo‘g‘ullarga|Rimliklarga|Inglizlarga|Salibchilarga
“Tib qonunlari” asarining muallifi kim?|Ibn Sino|Beruniy|Al-Xorazmiy|Farobiy
""",
"geografiya": """
O‘zbekiston poytaxti qaysi shahar?|Toshkent|Samarqand|Buxoro|Nukus
Fransiya poytaxti qaysi?|Parij|London|Rim|Berlin
Yaponiya poytaxti qaysi?|Tokio|Seul|Pekin|Kioto
Avstraliya poytaxti qaysi?|Kanberra|Sidney|Melburn|Pert
Turkiya poytaxti qaysi?|Anqara|Istanbul|Izmir|Antalya
Eng katta okean qaysi?|Tinch okeani|Atlantika okeani|Hind okeani|Shimoliy Muz okeani
Dunyodagi eng baland cho‘qqi qaysi?|Everest|K2|Elbrus|Kilimanjaro
Maydoni eng katta davlat qaysi?|Rossiya|Kanada|Xitoy|AQSH
Eng katta materik qaysi?|Yevrosiyo|Afrika|Antarktida|Avstraliya
Sahroyi Kabir qaysi qit’ada?|Afrika|Osiyo|Janubiy Amerika|Avstraliya
Amudaryo qaysi dengiz havzasiga quyiladi?|Orol|Kaspiy|Qora|Qizil
Braziliyada asosan qaysi tilda gapiriladi?|Portugal tilida|Ispan tilida|Ingliz tilida|Fransuz tilida
""",
"sport": """
Futbol jamoasida maydonda necha o‘yinchi bo‘ladi?|11|9|10|12
Basketbol jamoasida maydonda necha kishi o‘ynaydi?|5|6|7|11
Voleybol jamoasida maydonda necha kishi o‘ynaydi?|6|5|7|11
Yozgi Olimpiada necha yilda bir o‘tkaziladi?|4|2|3|5
Olimpiada bayrog‘ida nechta halqa bor?|5|4|6|7
Shaxmatda har bir o‘yinchida nechta dona bor?|16|12|18|32
Kurashda eng yuqori baho qaysi?|Halol|Yonbosh|Chala|Tanbeh
Tennisda “Uimbldon” turniri qaysi davlatda o‘tadi?|Buyuk Britaniya|Fransiya|AQSH|Avstraliya
2022-yilgi futbol bo‘yicha jahon chempioni kim?|Argentina|Fransiya|Braziliya|Xorvatiya
Futbol o‘yinining asosiy vaqti necha daqiqa?|90|60|80|120
Dzyudo qaysi mamlakatda paydo bo‘lgan?|Yaponiya|Xitoy|Koreya|Braziliya
Marafon masofasi taxminan necha kilometr?|42|21|30|50
""",
"ingliz": """
“Apple” so‘zining tarjimasi qaysi?|Olma|Nok|Uzum|Anor
“Kitob” inglizcha qanday bo‘ladi?|Book|Pen|Desk|Bag
“Go” fe’lining o‘tgan zamoni qaysi?|went|goed|gone|going
“Child” so‘zining ko‘pligi qaysi?|children|childs|childes|childrens
“Big” so‘zining antonimi qaysi?|small|tall|long|large
To‘g‘risini tanlang: She ___ a student.|is|are|am|be
To‘g‘risini tanlang: They ___ football every day.|play|plays|playing|is play
“Yesterday” nimani anglatadi?|Kecha|Bugun|Ertaga|Hozir
“Good” so‘zining qiyosiy darajasi qaysi?|better|gooder|best|more good
“Library” nima?|Kutubxona|Kitob do‘koni|Maktab|Muzey
“Always” so‘zining ma’nosi qaysi?|Har doim|Ba’zan|Hech qachon|Kamdan-kam
To‘g‘risini tanlang: I have ___ umbrella.|an|a|some|many
""",
"mantiq": """
Ketma-ketlikni davom ettiring: 2, 4, 8, 16, …|32|24|20|18
Ketma-ketlikni davom ettiring: 1, 1, 2, 3, 5, …|8|7|6|10
Ketma-ketlikni davom ettiring: 1, 4, 9, 16, …|25|20|24|36
3 ta mushuk 3 daqiqada 3 ta sichqon tutsa, 1 ta mushuk 1 ta sichqonni necha daqiqada tutadi?|3|1|9|6
Otaning 5 o‘g‘li bor, har birining 1 ta singlisi bor. Nechta farzand?|6|10|5|11
Qaysi biri og‘irroq: 1 kg paxtami yoki 1 kg temir?|Teng|Temir|Paxta|Aniqlab bo‘lmaydi
Poygada ikkinchi o‘rindagini quvib o‘tsangiz, nechanchi bo‘lasiz?|2|1|3|4
Qaysi oyda 28 kun bor?|Barcha oylarda|Faqat fevralda|Yanvarda|Hech qaysisida
100 ning yarmining yarmi nechaga teng?|25|50|20|75
Bugun chorshanba. 10 kundan keyin qaysi kun?|Shanba|Juma|Yakshanba|Dushanba
Uchburchak, kvadrat, beshburchakdan keyin qaysi shakl keladi?|Oltiburchak|Doira|Romb|Sakkizburchak
5 ta olmadan 3 tasini olsangiz, sizda nechta olma bo‘ladi?|3|2|5|8
""",
}.items()}
