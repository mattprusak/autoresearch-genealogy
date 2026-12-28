"""Translations for the offline family page (English and Russian)."""

from __future__ import annotations

LANGS = ("en", "ru")

EVENT_WORDS = {
    "en": {
        "birth": "Born",
        "baptism": "Baptized",
        "christening": "Baptized",
        "death": "Died",
        "burial": "Buried",
        "cremation": "Cremated",
        "marriage": "Married",
        "immigration": "Arrived",
        "emigration": "Left home",
        "naturalization": "Became a citizen",
        "occupation": "Worked as",
        "residence": "Lived",
        "census": "Counted in the census",
        "military": "Military service",
        "education": "School",
        "religion": "Religion",
        "will": "Will",
        "probate": "Probate",
    },
    "ru": {
        "birth": "Рождение",
        "baptism": "Крещение",
        "christening": "Крещение",
        "death": "Смерть",
        "burial": "Погребение",
        "cremation": "Кремация",
        "marriage": "Брак",
        "immigration": "Переезд (прибытие)",
        "emigration": "Отъезд",
        "naturalization": "Натурализация",
        "occupation": "Занятие",
        "residence": "Место жительства",
        "census": "Перепись",
        "military": "Военная служба",
        "education": "Образование",
        "religion": "Вероисповедание",
        "will": "Завещание",
        "probate": "Наследство",
    },
}

UI = {
    "en": {
        "default_title": "Our family tree",
        "hidden_name": "Living",
        "unknown_name": "Name unknown",
        "hidden_source": "A source that may name a living relative",
        "years_to": " to ",
        "years_born": "born ",
        "years_died": "died ",
        "find_placeholder": "Find a person",
        "open_all": "Open every line",
        "close_all": "Close older lines",
        "print": "Print",
        "key_label": "What the lines mean",
        "key_strong": "A record supports it",
        "key_moderate": "Likely",
        "key_speculative": "A guess",
        "key_unsourced": "No source yet",
        "key_known": "Known to the family",
        "key_dashed": "Dashed cards stand behind a weaker step",
        "sheet_label": "Family tree. Scroll sideways to go back in time.",
        "stops_title_proved": "Where the proof stops",
        "stops_title_sources": "Where the sources stop",
        "stops_intro": "One weak step makes everybody behind it uncertain. The steps with the most people behind them come first, so the first one is the best record to look for next.",
        "ask_title": "What do you remember?",
        "ask_intro": "These questions come from the gaps in this tree. Ask before you record. Write down who said it and when, because a memory is a clue and not yet proof. The words in brackets say who the person is to the start of this tree.",
        "footer": "Details of living people are left out of this page. Made with autoresearch-genealogy.",
        "noscript": "This page needs JavaScript to draw the tree.",
        "word_strong": "A record supports this",
        "word_moderate": "Likely",
        "word_speculative": "A guess",
        "word_unsourced": "No source yet",
        "word_known": "Known to the family",
        "no_dates": "No dates yet",
        "more_suffix": " more",
        "show_ancestors": "Show the ancestors of ",
        "close": "Close",
        "living_note": "This person may be living, so nothing more is shown.",
        "weak_prefix": "At least one step between this person and the start of the tree ",
        "weak_proved": "is not proved.",
        "weak_source": "has no good source.",
        "appearances_prefix": "This person is an ancestor on ",
        "appearances_suffix": " lines, because relatives married.",
        "life": "Life",
        "parents_how": "Parents, and how we know",
        "parents": "Parents",
        "not_known": "Not known yet.",
        "source_prefix": "Source: ",
        "settle_prefix": "What would settle it: ",
        "married_to": "Married to",
        "children": "Children",
        "notes": "Notes",
        "sources": "Sources",
        "in_file_one": "The family file names 1 source.",
        "in_file_many": "The family file names {n} sources.",
        "nobody_found": "Nobody by that name",
        "no_parents": "No parents are entered yet.",
        "sum_ancestor_one": " ancestor",
        "sum_ancestor_many": " ancestors",
        "sum_over": " over ",
        "sum_generations": " generations. ",
        "sum_is": " is",
        "sum_are": " are",
        "sum_connected": " connected by steps that ",
        "sum_all_proved": "are all proved",
        "sum_all_source": "all have a source",
        "sum_counting": ", counting from the steps the family knows. ",
        "sum_more": " more ",
        "sum_known_tail": " known to the family without a record here.",
        "to_word": " to ",
        "person_one": "person",
        "person_many": "people",
    },
    "ru": {
        "default_title": "Наше семейное дерево",
        "hidden_name": "Живой человек",
        "unknown_name": "Имя неизвестно",
        "hidden_source": "Источник, который может называть живого родственника",
        "years_to": " — ",
        "years_born": "род. ",
        "years_died": "ум. ",
        "find_placeholder": "Найти человека",
        "open_all": "Раскрыть все линии",
        "close_all": "Свернуть старшие линии",
        "print": "Печать",
        "key_label": "Обозначение линий",
        "key_strong": "Подтверждено документом",
        "key_moderate": "Вероятно",
        "key_speculative": "Предположение",
        "key_unsourced": "Нет источника",
        "key_known": "Известно семье",
        "key_dashed": "Пунктирные карточки стоят за более слабым шагом",
        "sheet_label": "Семейное дерево. Прокрутите вправо, чтобы уйти вглубь поколений.",
        "stops_title_proved": "Где обрывается доказательство",
        "stops_title_sources": "Где обрываются источники",
        "stops_intro": "Один слабый шаг делает неопределёнными всех предков за ним. Вверху списка — шаги, от которых зависит больше всего людей: именно их лучше проверять по архивам в первую очередь.",
        "ask_title": "Что вы помните?",
        "ask_intro": "Эти вопросы собраны по пробелам в дереве. Спрашивайте перед тем, как записывать. Отмечайте, кто и когда это сказал: семейная память — ценная зацепка, но ещё не доказательство. В скобках указано родство к началу дерева.",
        "footer": "Личные данные живых людей на эту страницу не попадают. Сделано с помощью autoresearch-genealogy.",
        "noscript": "Для отображения дерева требуется JavaScript.",
        "word_strong": "Подтверждено документом",
        "word_moderate": "Вероятно",
        "word_speculative": "Предположение",
        "word_unsourced": "Нет источника",
        "word_known": "Известно семье",
        "no_dates": "Даты пока неизвестны",
        "more_suffix": " ещё",
        "show_ancestors": "Показать предков: ",
        "close": "Закрыть",
        "living_note": "Этот человек может быть жив, поэтому подробности скрыты.",
        "weak_prefix": "Хотя бы один шаг между этим человеком и началом дерева ",
        "weak_proved": "не доказан.",
        "weak_source": "не имеет надёжного источника.",
        "appearances_prefix": "Этот человек встречается среди предков на ",
        "appearances_suffix": " линиях из-за браков между родственниками.",
        "life": "Жизнь",
        "parents_how": "Родители и уровень доказательства",
        "parents": "Родители",
        "not_known": "Пока неизвестно.",
        "source_prefix": "Источник: ",
        "settle_prefix": "Что закроет вопрос: ",
        "married_to": "Супруг(а)",
        "children": "Дети",
        "notes": "Заметки",
        "sources": "Источники",
        "in_file_one": "В файле указан 1 источник.",
        "in_file_few": "В файле указаны {n} источника.",
        "in_file_many": "В файле указано {n} источников.",
        "nobody_found": "Никого с таким именем не найдено",
        "no_parents": "Родители пока не указаны.",
        "sum_ancestor_one": " предок",
        "sum_ancestor_few": " предка",
        "sum_ancestor_many": " предков",
        "sum_over": " в ",
        "sum_generations_one": " поколении. ",
        "sum_generations_few": " поколениях. ",
        "sum_generations_many": " поколениях. ",
        "sum_is": "",
        "sum_are": "",
        "sum_connected": " соединён шагами, которые ",
        "sum_connected_few": " соединены шагами, которые ",
        "sum_connected_many": " соединены шагами, которые ",
        "sum_all_proved": "полностью доказаны",
        "sum_all_source": "подкреплены источниками",
        "sum_counting": ", считая шаги, известные семье. ",
        "sum_more": "Ещё ",
        "sum_known_tail_one": " известен семье без документа в этом файле.",
        "sum_known_tail_few": " известны семье без документа в этом файле.",
        "sum_known_tail_many": " известны семье без документа в этом файле.",
        "to_word": " → ",
        "person_one": "человек",
        "person_few": "человека",
        "person_many": "человек",
    },
}


def check_lang(lang: str) -> str:
    if lang not in LANGS:
        choices = ", ".join(LANGS)
        raise ValueError(f"Unsupported language '{lang}'. Choose from: {choices}.")
    return lang


def ui(lang: str = "en") -> dict[str, str]:
    return dict(UI[check_lang(lang)])


def event_word(kind: str, lang: str = "en") -> str:
    words = EVENT_WORDS[check_lang(lang)]
    return words.get(kind, kind.replace("_", " ").capitalize())


def relationship(generation: int, sex: str | None, lang: str = "en") -> str:
    """Localized relationship label. Generation 1 is the start of the tree."""
    check_lang(lang)
    code = (sex or "").upper()[:1]
    if lang == "ru":
        if generation <= 1:
            return "Начало дерева"
        if generation == 2:
            return {"F": "Мать", "M": "Отец"}.get(code, "Родитель")
        grand = {"F": "бабушка", "M": "дедушка"}.get(code, "прародитель")
        greats = generation - 3
        if greats == 0:
            return grand.capitalize()
        if greats <= 2:
            return ("пра" * greats + grand).capitalize()
        return f"{greats}-пра{grand}"
    if generation <= 1:
        return "Start of this tree"
    if generation == 2:
        return {"F": "Mother", "M": "Father"}.get(code, "Parent")
    grand = {"F": "grandmother", "M": "grandfather"}.get(code, "grandparent")
    greats = generation - 3
    if greats <= 2:
        return ("great-" * greats + grand).capitalize()
    return f"{greats} times great-{grand}".capitalize()


QUESTION_INTRO = {
    "en": [
        "Ask permission before you record.",
        "Write down who said it and when. Family memory gives us clues to check against records.",
        "The words in brackets say who the person is to the start of this tree.",
    ],
    "ru": [
        "Перед записью спросите разрешения.",
        "Записывайте, кто и когда это сказал. Семейная память даёт зацепки для проверки по документам.",
        "В скобках указано родство к началу дерева.",
    ],
}

QUESTION_CLOSING = {
    "en": [
        "What family story would you like the next generation to remember?",
        "Which object in the family has a story, and who has it now?",
        "Is there a photograph we could look at together and write the names on?",
    ],
    "ru": [
        "Какую семейную историю вам хотелось бы сохранить для следующих поколений?",
        "Какая вещь в семье связана с историей и у кого она сейчас хранится?",
        "Есть ли фотография, которую мы можем вместе посмотреть и подписать имена?",
    ],
}

QUESTION_TEMPLATES = {
    "en": {
        "birthday_conflict": "The file gives {y1} and {y2} for {subject}’s birth. Do you remember a birthday?",
        "parentage": "What makes us think {subject} was the {child_word} of {parent}?",
        "child_f": "daughter",
        "child_m": "son",
        "child_u": "child",
        "maiden": "What was {subject}’s last name before she married?",
        "parents_none": "What do you remember hearing about {subject}’s parents?",
        "parents_one": "Do you remember the name of {subject}’s {other_parent}?",
        "other_mother": "mother",
        "other_father": "father",
        "other_parent": "other parent",
        "migration": "What town did {subject} live in before leaving the country?",
        "birthplace": "What town was {subject} born in?",
        "work": "What did {subject} do for work?",
        "burial": "Where is {subject} buried?",
        "siblings": "What were the names of {subject}’s brothers and sisters, if any?",
        "papers": "Who might have {subject}’s letters, family Bible or other papers?",
    },
    "ru": {
        "birthday_conflict": "В записях для «{subject}» указаны {y1} и {y2} годы рождения. Помните ли вы дату рождения?",
        "parentage": "Почему мы считаем, что «{subject}» — {child_word} родителя «{parent}»?",
        "child_f": "дочь",
        "child_m": "сын",
        "child_u": "ребёнок",
        "maiden": "Какой была девичья фамилия у «{subject}»?",
        "parents_none": "Что вам рассказывали о родителях «{subject}»?",
        "parents_one": "Помните ли вы имя {other_parent} у «{subject}»?",
        "other_mother": "матери",
        "other_father": "отца",
        "other_parent": "второго родителя",
        "migration": "В каком городе или селе жил(а) «{subject}» до переезда?",
        "birthplace": "В каком городе или селе родился/родилась «{subject}»?",
        "work": "Кем работал(а) «{subject}»?",
        "burial": "Где похоронен(а) «{subject}»?",
        "siblings": "Как звали братьев и сестёр «{subject}», если они были?",
        "papers": "У кого могут храниться письма, документы или старые бумаги «{subject}»?",
    },
}


def _short_date(text: str, lang: str) -> str:
    if lang != "ru" or not text:
        return text
    for en, ru in (("about ", "ок. "), ("before ", "до "), ("after ", "после "), (" or later", " или позже")):
        text = text.replace(en, ru)
    return text


REASONS_RU = {
    "No record is attached to this step.": "К этому шагу не прикреплён ни один документ.",
    "This person has sources, but none is attached to the birth or the family link.": "У этого человека есть источники, но ни один не привязан к рождению или связи с родителями.",
    "A source is attached, but nobody has rated it. Check that it names the parent.": "Источник прикреплён, но ещё не оценён. Проверьте, что в нём указан родитель.",
    "The parent row cites a record without grading this step.": "В строке родителя указан источник, но уровень уверенности не проставлен.",
    "A source is attached to the family as a whole. Check that it names this child.": "Источник прикреплён к семье в целом. Проверьте, что в нём указан этот ребёнок.",
    "A source is attached, and this file gives it the top rating (3 of 3).": "Источник прикреплён, и в файле ему присвоен высший рейтинг (3 из 3).",
    "A source is attached, but this file rates it 2 of 3. Check that it names the parent.": "Источник прикреплён, но в файле он оценён на 2 из 3. Проверьте, что в нём указан родитель.",
    "The best source is rated weak in this file (1 of 3).": "Наилучший источник в этом файле оценён как слабый (1 из 3).",
    "The best source is rated unreliable in this file (0 of 3).": "Наилучший источник в этом файле оценён как ненадёжный (0 из 3).",
    "The source is another family tree, which may repeat a mistake.": "Источник представляет собой другое семейное дерево, которое может повторять ошибку.",
    "This file marks the link to this family as proven.": "В этом файле связь с этой семьёй отмечена как доказанная.",
    "Someone marked this link to the family as challenged.": "Кто-то отметил эту связь с семьёй как оспоренную.",
    "Taken as known, because this person may be living. A birth certificate settles it.": "Принято как известное, поскольку этот человек может быть жив. Свидетельство о рождении подтвердит это.",
    "The Parent Links table grades this step as strong.": "В таблице Parent Links этот шаг оценён как подтверждённый документом.",
    "The Parent Links table grades this step as moderate.": "В таблице Parent Links этот шаг оценён как вероятный.",
    "The Parent Links table grades this step as speculative.": "В таблице Parent Links этот шаг оценён как предположение.",
    "The Parent Links table grades this step as unsourced.": "В таблице Parent Links этот шаг отмечен без источника.",
}


def translate_reason(reason: str | None, lang: str = "en") -> str:
    """Translate standard step reason strings when a Russian equivalent exists."""
    text = reason or ""
    if check_lang(lang) != "ru" or not text:
        return text
    return REASONS_RU.get(text, text)


def format_years(person, lang: str = "en") -> str:
    """Format birth/death summary years in the requested language."""
    strings = UI[check_lang(lang)]
    born, died = (_short_date(e.date.short, lang) if e and e.date else "" for e in (person.birth, person.death))
    if born and died:
        return f"{born}{strings['years_to']}{died}"
    if born:
        return f"{strings['years_born']}{born}"
    return f"{strings['years_died']}{died}" if died else ""
