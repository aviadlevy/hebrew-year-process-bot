
import re

from hypb.dates_helper import (
    get_current_date,
    get_current_parashah,
    get_upcoming_holiday,
)


def get_default_reply(question: str) -> str:
    if re.search(r"[א-ת]", question):
        return "לא הבנתי את השאלה. אפשר לשאול ״מה התאריך?״ או לכתוב ״עזרה״ לרשימת הפקודות."
    return "I'm not sure what you mean. Try asking “What's the date?” or send “help” for all commands."


def get_eng_help():
    return (
        "Mention me with one of these keywords:\n"
        "date — today's Hebrew date\n"
        "parasha or parashah — this week's Torah portion\n"
        "holiday or yom tov — the next holiday and how many days until it starts\n"
        "help — show this guide (עזרה for Hebrew)"
    )


def get_heb_help():
    return (
        "אפשר לתייג אותי עם אחת ממילות המפתח הבאות:\n"
        "תאריך — התאריך העברי היום\n"
        "פרשה או פרשת — פרשת השבוע\n"
        "חג או יום טוב — החג הקרוב וכמה ימים נותרו עד אליו\n"
        "עזרה — הצגת המדריך הזה (help באנגלית)"
    )


def get_eng_date():
    return f"The date is:\n{get_current_date(lang='eng')}"


def get_heb_date():
    return f"התאריך הוא:\n{get_current_date(lang='heb')}"


def get_eng_parashah():
    return f"The Parashah is {get_current_parashah(lang='eng')}"


def get_heb_parashah():
    return f"פרשת השבוע היא פרשת {get_current_parashah(lang='heb')}"


def get_eng_yom_tov():
    upcoming_holiday, days_delta = get_upcoming_holiday(lang="eng")
    return f"The upcoming holiday is {upcoming_holiday} and it'll arrive in {days_delta} days"


def get_heb_yom_tov():
    upcoming_holiday, days_delta = get_upcoming_holiday(lang="heb")
    return f"החג הקרוב הוא {upcoming_holiday}. החג יגיע בעוד {days_delta} ימים"


MESSAGES = {
    "help": {"heb": get_heb_help, "eng": get_eng_help},
    "date": {"heb": get_heb_date, "eng": get_eng_date},
    "parashah": {"heb": get_heb_parashah, "eng": get_eng_parashah},
    "yom_tov": {"heb": get_heb_yom_tov, "eng": get_eng_yom_tov},
}
