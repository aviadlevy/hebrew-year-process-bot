"""What the replier does with one mention: answer it, leave it, or give up on it."""

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from mastodon.return_types import Notification
from mastodon.types_base import try_cast_recurse

from hypb.mention_handler import MentionHandler

NOW = datetime(2026, 10, 9, 12, 0, 0, tzinfo=UTC)
MAX_AGE = timedelta(minutes=30)


def mention(content="What's the date?", notification_id="629782824", age=timedelta(seconds=5)):
    return {
        "id": notification_id,
        "type": "mention",
        "created_at": NOW - age,
        "account": {"acct": "someone@mastodon.social"},
        "status": {
            "id": "117",
            "content": content,
            "url": "https://mastodon.social/@someone/117",
            "language": "en",
            "visibility": "public",
        },
    }


def build(client=None):
    client = client or MagicMock()
    notify = MagicMock(return_value=True)
    handler = MentionHandler(client, notify, max_age=MAX_AGE, now=lambda: NOW)
    return handler, client, notify


def test_a_matching_mention_is_answered_and_reported():
    handler, client, notify = build()
    notification = mention("What's the date?")

    handler.handle(notification)

    client.status_reply.assert_called_once()
    assert client.status_reply.call_args.kwargs["to_status"] is notification["status"]
    notify.assert_called_once()
    assert "✅ <b>Replied</b>" in notify.call_args.args[0].html


def test_help_explains_the_keywords_even_when_one_is_in_the_question():
    handler, client, _ = build()

    handler.handle(mention('<p><a href="https://example.org/@bot">@bot</a> HELP with date?</p>'))

    reply = client.status_reply.call_args.kwargs["status"]
    assert "date" in reply and "Hebrew date" in reply
    assert "parasha" in reply and "Torah portion" in reply
    assert "holiday" in reply and "yom tov" in reply and "days" in reply


def test_hebrew_help_lists_the_hebrew_keywords_and_aliases():
    handler, client, _ = build()

    handler.handle(mention("<p>עזרה?</p>"))

    reply = client.status_reply.call_args.kwargs["status"]
    assert "תאריך" in reply and "התאריך העברי" in reply
    assert "פרשה" in reply and "פרשת" in reply
    assert "חג" in reply and "יום טוב" in reply and "ימים" in reply


def test_help_inside_a_link_target_or_a_longer_word_gets_the_default_not_the_guide():
    handler, client, _ = build()

    handler.handle(mention('<p><a href="https://example.org/help">helpful</a></p>'))

    assert "Try asking" in client.status_reply.call_args.kwargs["status"]


def test_the_reply_carries_an_idempotency_key_from_the_notification_id():
    """A crash between posting and saving the cursor must not double-post.

    The poller retries that mention after a restart; Mastodon drops the second
    post when the key repeats.
    """
    handler, client, _ = build()

    handler.handle(mention(notification_id="629782824"))

    assert client.status_reply.call_args.kwargs["idempotency_key"] == "hypb-mention-629782824"


def test_an_unknown_top_level_mention_gets_a_hint_and_is_reported_as_answered():
    handler, client, notify = build()
    notification = mention('<p><a href="https://example.org/@date">@date</a> What can you do?</p>')
    notification["status"]["in_reply_to_id"] = None

    handler.handle(notification)

    client.status_reply.assert_called_once()
    reply = client.status_reply.call_args.kwargs["status"]
    assert "Try asking" in reply and "date" in reply and "help" in reply
    assert "<b>Replied</b>" in notify.call_args.args[0].html


@pytest.mark.parametrize("content", ["Thanks!", "🙏"])
def test_a_reply_with_no_keyword_is_left_alone_but_still_reported(content, caplog):
    handler, client, notify = build()
    notification = mention(content)
    notification["status"]["in_reply_to_id"] = "116"

    with caplog.at_level(logging.INFO, logger="hypb.mention_handler"):
        handler.handle(notification)

    client.status_reply.assert_not_called()
    assert "💤 <b>No keyword matched</b>" in notify.call_args.args[0].html
    assert "no keyword matched" in caplog.text


@pytest.mark.parametrize(
    ("question", "answer"),
    [("parashat hashavua", "The Parashah is"), ("holidays", "The upcoming holiday is"), ("dates", "The date is")],
)
def test_calendar_keywords_still_work_in_replies(question, answer):
    handler, client, _ = build()
    notification = mention(question)
    notification["status"]["in_reply_to_id"] = "116"

    handler.handle(notification)

    assert client.status_reply.call_args.kwargs["status"].startswith(answer)


def test_a_mention_older_than_the_limit_is_skipped_and_reported():
    """After a long outage the replier must not answer questions nobody is waiting on."""
    handler, client, notify = build()

    handler.handle(mention(age=MAX_AGE + timedelta(minutes=1)))

    client.status_reply.assert_not_called()
    assert "⏭ <b>Skipped</b> · 31 min old" in notify.call_args.args[0].html


def test_a_mention_exactly_at_the_limit_is_still_answered():
    handler, client, _ = build()

    handler.handle(mention(age=MAX_AGE))

    client.status_reply.assert_called_once()


def test_a_failed_reply_is_reported_once_with_its_traceback_without_raising():
    """One card, not a card plus a separate exception alert, for one failed mention."""
    client = MagicMock()
    client.status_reply.side_effect = RuntimeError("boom")
    handler, _, notify = build(client)

    handler.handle(mention())

    notify.assert_called_once()
    card = notify.call_args.args[0].html
    assert "❌ <b>Reply failed</b>" in card
    assert "RuntimeError(&#x27;boom&#x27;)" in card
    assert "<blockquote expandable>Traceback" in card


def test_a_notifier_that_reports_failure_does_not_undo_the_reply():
    client = MagicMock()
    handler = MentionHandler(client, MagicMock(return_value=False), max_age=MAX_AGE, now=lambda: NOW)

    handler.handle(mention())

    client.status_reply.assert_called_once()


def test_the_mention_and_the_reply_are_logged(caplog):
    handler, _, _ = build()

    with caplog.at_level(logging.INFO, logger="hypb.mention_handler"):
        handler.handle(mention("What's the date?"))

    assert "status_id=117" in caplog.text
    assert "from=@someone@mastodon.social" in caplog.text
    assert "replying to status_id=117" in caplog.text


@pytest.mark.parametrize("content", ["hello", "What's the date?"])
def test_another_bot_cannot_start_a_reply_loop(content):
    handler, client, notify = build()
    notification = mention(content)
    notification["account"]["bot"] = True

    handler.handle(notification)

    client.status_reply.assert_not_called()
    assert "<b>Ignored bot</b>" in notify.call_args.args[0].html


def test_a_skipped_mention_says_how_old_it_was(caplog):
    handler, _, _ = build()

    with caplog.at_level(logging.INFO, logger="hypb.mention_handler"):
        handler.handle(mention(age=timedelta(hours=2)))

    assert "too old" in caplog.text


def test_a_failure_is_logged_with_its_traceback(caplog):
    """An alert alone loses the stack; the log has to keep it."""
    client = MagicMock()
    client.status_reply.side_effect = RuntimeError("boom")
    handler, _, _ = build(client)

    with caplog.at_level(logging.ERROR, logger="hypb.mention_handler"):
        handler.handle(mention())

    assert "failed to handle mention" in caplog.text
    assert "RuntimeError: boom" in caplog.text


def test_a_real_mastodon_py_notification_is_handled():
    """The plain dicts above are stand-ins; production hands over mastodon-py's typed objects.

    Ids arrive as strings and created_at as an aware datetime, and the age check
    subtracts it from now, so this is the contract that must hold across a
    mastodon-py upgrade.
    """
    notification = try_cast_recurse(
        Notification,
        {
            "id": "629782824",
            "type": "mention",
            "created_at": "2026-10-09T11:59:55.000Z",
            "account": {"id": "9", "acct": "someone@mastodon.social"},
            "status": {
                "id": "117",
                "content": "<p>What's the date?</p>",
                "url": "https://mastodon.social/@someone/117",
                "created_at": "2026-10-09T11:59:55.000Z",
            },
        },
    )
    handler, client, notify = build()

    handler.handle(notification)

    assert client.status_reply.call_args.kwargs["idempotency_key"] == "hypb-mention-629782824"
    assert "✅ <b>Replied</b>" in notify.call_args.args[0].html
