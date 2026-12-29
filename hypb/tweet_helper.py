import re

from hypb.constant import EMPTY_SYMBOL, PROGRESS_BAR_WIDTH, PROGRESS_SYMBOL
from hypb.lang import MESSAGES


def get_last_state(toots):
    """
    extract the last state from Mastodon

    :param toots: toots from Mastodon
    :return:
    """
    for toot in toots:
        match = re.match(r"^<p>[%s%s]{%d}\s(\d+)" % (EMPTY_SYMBOL, PROGRESS_SYMBOL, PROGRESS_BAR_WIDTH) + "%</p>$", toot["content"])  # noqa: UP031
        if match:
            return int(match.group(1))


def should_tweet(last_state, current_state):
    # A platform with no recorded percentage has nothing to compare against.
    # The old code let get_last_state()'s None reach the expression below and
    # crashed on `current_state > None`; the caller now records the current
    # percentage instead of posting it.
    if last_state is None:
        return False
    return current_state > last_state or (last_state == 100 and current_state == 0)  # noqa: PLR2004


def get_text_to_reply(text):
    # A mention can be plain text or Mastodon HTML. Match the word after
    # a tag or whitespace, not a URL path or a longer word like "helpful".
    if re.search(r"(?:^|[\s>])help\b", text):
        return MESSAGES["help"]["eng"]()
    if re.search(r"(?:^|[\s>])עזרה\b", text):
        return MESSAGES["help"]["heb"]()
    return _get_calendar_reply(text)


def _get_calendar_reply(text):
    if "date" in text:
        return MESSAGES["date"]["eng"]()
    elif "תאריך" in text:
        return MESSAGES["date"]["heb"]()
    elif "parasha" in text:
        return MESSAGES["parashah"]["eng"]()
    elif any(x in text for x in ["פרשה", "פרשת"]):
        return MESSAGES["parashah"]["heb"]()
    elif any(x in text for x in ["holiday", "yom tov"]):
        return MESSAGES["yom_tov"]["eng"]()
    elif any(x in text for x in ["חג", "יום טוב"]):
        return MESSAGES["yom_tov"]["heb"]()
