"""The contact form and the support workflow: messages, replies, status and attachments."""

from __future__ import annotations

import uuid
from collections.abc import Callable

import httpx
import pytest

from tests.api.conftest import Customer
from toolshop_api_tests.contact import MESSAGE_STATUSES, ContactApi
from toolshop_api_tests.mailbox import MailCatcher

pytestmark = pytest.mark.regression

CONTACT_MAIL_SUBJECT = "Contact"
NOT_FOUND_ID = "no-such-message"


def sender() -> dict[str, str]:
    """Name and address of an anonymous sender; anonymous messages need both."""
    return {"name": "Visitor", "email": f"visitor.{uuid.uuid4().hex[:10]}@example.test"}


def anonymous_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {"subject": "Order question", "message": "Where is my order?"}
    body.update(sender())
    body.update(overrides)
    return body


def sender_of(data: dict[str, object]) -> dict[str, object]:
    return {"name": data["name"], "email": data["email"]}


@pytest.mark.case("CON-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_a_visitor_can_send_a_message_without_logging_in(anonymous_contact: ContactApi) -> None:
    data = anonymous_body()

    response = anonymous_contact.post(data)

    assert response.status_code == 200
    stored = response.json()
    assert stored["status"] == "NEW"
    assert stored["subject"] == data["subject"]
    assert stored["email"] == data["email"]
    assert stored.get("user_id") is None


@pytest.mark.case("CON-002")
@pytest.mark.risk("high")
def test_a_logged_in_customer_does_not_need_to_give_a_name_or_address(
    customer: Customer,
) -> None:
    message = customer.contact.send("Hello there", "Message from a customer")

    assert message.user_id == customer.id
    assert message.status == "NEW"


@pytest.mark.case("CON-003")
@pytest.mark.risk("medium")
def test_sending_a_message_e_mails_the_sender(
    anonymous_contact: ContactApi, mailbox: MailCatcher
) -> None:
    data = anonymous_body()
    anonymous_contact.send(str(data["subject"]), str(data["message"]), **sender_of(data))

    mail = mailbox.wait_for(str(data["email"]), CONTACT_MAIL_SUBJECT)

    assert mail.recipients


@pytest.mark.case("CON-004")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("field", ["subject", "message"])
def test_a_message_needs_a_subject_and_a_text(anonymous_contact: ContactApi, field: str) -> None:
    data = anonymous_body()
    del data[field]

    response = anonymous_contact.post(data)

    assert response.status_code == 422
    assert field in response.json()


@pytest.mark.case("CON-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_an_empty_subject_is_rejected(anonymous_contact: ContactApi) -> None:
    response = anonymous_contact.post(anonymous_body(subject=""))

    assert response.status_code == 422
    assert "subject" in response.json()


@pytest.mark.case("CON-006")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_malformed_sender_address_is_rejected(anonymous_contact: ContactApi) -> None:
    response = anonymous_contact.post(anonymous_body(email="abc"))

    assert response.status_code == 422
    assert "email" in response.json()


@pytest.mark.case("CON-007")
@pytest.mark.risk("medium")
@pytest.mark.parametrize(("field", "length"), [("subject", 120), ("message", 250), ("name", 60)])
def test_fields_of_the_maximum_length_are_accepted(
    anonymous_contact: ContactApi, field: str, length: int
) -> None:
    # The name is capped at 60 here, not 120: see DEF-040 for what happens beyond that.
    assert anonymous_contact.post(anonymous_body(**{field: "x" * length})).status_code == 200


@pytest.mark.case("CON-008")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(("field", "length"), [("subject", 121), ("message", 251), ("name", 121)])
def test_fields_longer_than_the_maximum_are_rejected(
    anonymous_contact: ContactApi, field: str, length: int
) -> None:
    response = anonymous_contact.post(anonymous_body(**{field: "x" * length}))

    assert response.status_code == 422
    assert field in response.json()


@pytest.mark.case("CON-009")
@pytest.mark.risk("low")
def test_markup_in_a_message_is_stored_as_plain_text(anonymous_contact: ContactApi) -> None:
    text = "<script>alert(1)</script>"

    stored = anonymous_contact.send("Markup", text, **sender())

    assert stored.message == text


@pytest.mark.case("CON-010")
@pytest.mark.risk("high")
def test_a_customer_sees_only_their_own_messages_and_an_administrator_sees_all(
    customer: Customer, other_customer: Customer, admin_contact: ContactApi
) -> None:
    mine = customer.contact.send("Mine", "my message")
    theirs = other_customer.contact.send("Theirs", "their message")

    own_ids = {m.id for m in customer.contact.messages_page().data}
    admin_ids = {m.id for m in admin_contact.messages_page().data}

    assert own_ids == {mine.id}
    assert {mine.id, theirs.id} <= admin_ids


@pytest.mark.case("CON-011")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "call",
    [
        lambda api: api.list_messages(),
        lambda api: api.get("any-message"),
        lambda api: api.reply("any-message", {"message": "x"}),
        lambda api: api.set_status("any-message", "RESOLVED"),
    ],
    ids=["list", "get", "reply", "set-status"],
)
def test_reading_and_managing_messages_needs_a_login(
    anonymous_contact: ContactApi, call: Callable[[ContactApi], httpx.Response]
) -> None:
    assert call(anonymous_contact).status_code == 401


@pytest.mark.case("CON-012")
@pytest.mark.risk("medium")
def test_a_customer_and_an_administrator_can_read_a_message_by_id(
    customer: Customer, admin_contact: ContactApi
) -> None:
    sent = customer.contact.send("Readable", "read me")

    assert customer.contact.message(sent.id).message == "read me"
    assert admin_contact.message(sent.id).user_id == customer.id


@pytest.mark.case("CON-013")
@pytest.mark.risk("high")
def test_the_customer_and_support_can_exchange_replies(
    customer: Customer, admin_contact: ContactApi
) -> None:
    sent = customer.contact.send("Conversation", "first message")

    assert customer.contact.reply(sent.id, {"message": "Any update?"}).status_code == 201
    assert admin_contact.reply(sent.id, {"message": "We are on it."}).status_code == 201

    replies = [reply.message for reply in admin_contact.message(sent.id).replies]
    assert replies == ["Any update?", "We are on it."]


@pytest.mark.case("CON-014")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_reply_needs_text_of_at_most_250_characters(customer: Customer) -> None:
    sent = customer.contact.send("Replies", "message")

    empty = customer.contact.reply(sent.id, {})
    too_long = customer.contact.reply(sent.id, {"message": "m" * 251})
    longest = customer.contact.reply(sent.id, {"message": "m" * 250})

    assert empty.status_code == too_long.status_code == 422
    assert longest.status_code == 201


@pytest.mark.case("CON-015")
@pytest.mark.risk("high")
@pytest.mark.parametrize("status", [s for s in MESSAGE_STATUSES if s != "NEW"])
def test_support_can_move_a_message_through_its_workflow(
    customer: Customer, admin_contact: ContactApi, status: str
) -> None:
    sent = customer.contact.send("Workflow", "message")

    response = admin_contact.set_status(sent.id, status)

    assert response.status_code == 200
    assert admin_contact.message(sent.id).status == status


@pytest.mark.case("CON-016")
@pytest.mark.risk("low")
def test_a_resolved_message_can_be_reopened(customer: Customer, admin_contact: ContactApi) -> None:
    sent = customer.contact.send("Reopen", "message")
    admin_contact.set_status(sent.id, "RESOLVED")

    admin_contact.set_status(sent.id, "NEW")

    assert admin_contact.message(sent.id).status == "NEW"


@pytest.mark.case("CON-017")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_an_unknown_status_is_rejected_and_the_status_stays(
    customer: Customer, admin_contact: ContactApi
) -> None:
    sent = customer.contact.send("Bad status", "message")

    response = admin_contact.set_status(sent.id, "DONE")

    assert response.status_code == 422
    assert "status" in response.json()["errors"]
    assert admin_contact.message(sent.id).status == "NEW"


@pytest.mark.case("CON-018")
@pytest.mark.risk("medium")
def test_an_empty_text_file_can_be_attached_to_a_message(customer: Customer) -> None:
    sent = customer.contact.send("Attachment", "message")

    response = customer.contact.attach_file(sent.id, filename="note.txt", content=b"")

    assert response.status_code == 200
    assert response.json() == {"success": True}


@pytest.mark.case("CON-019")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("filename", "content", "reason"),
    [
        ("note.txt", b"has content", "empty"),
        ("script.php", b"", "txt"),
        ("image.png", b"", "txt"),
    ],
    ids=["not-empty", "php", "png"],
)
def test_other_attachments_are_refused(
    customer: Customer, filename: str, content: bytes, reason: str
) -> None:
    sent = customer.contact.send("Attachment", "message")

    response = customer.contact.attach_file(sent.id, filename=filename, content=content)

    assert response.status_code == 400
    assert reason in response.json()["errors"][0]


@pytest.mark.case("CON-020")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_attaching_nothing_is_refused(customer: Customer) -> None:
    sent = customer.contact.send("Attachment", "message")

    response = customer.contact.attach_nothing(sent.id)

    assert response.status_code == 400
    assert response.json()["errors"] == ["No file attached."]


@pytest.mark.case("CON-021")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-039")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-039 (candidate): a visitor's message without a name or an address returns 500 "
    "and exposes the exception; it should be a validation error",
)
@pytest.mark.parametrize("field", ["name", "email"])
def test_a_visitors_message_without_name_or_address_is_a_validation_error(
    anonymous_contact: ContactApi, field: str
) -> None:
    data = anonymous_body()
    del data[field]

    response = anonymous_contact.post(data)

    assert response.status_code == 422


@pytest.mark.case("CON-022")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-040")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-040 (candidate): a sender name of more than 60 characters returns 500 although "
    "validation allows 120",
)
def test_a_sender_name_of_the_allowed_maximum_length_is_accepted(
    anonymous_contact: ContactApi,
) -> None:
    assert anonymous_contact.post(anonymous_body(name="n" * 120)).status_code == 200


@pytest.mark.case("CON-023")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-041")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-041 (candidate): an unknown message, or one that belongs to someone else, "
    "answers 200 with an empty list instead of 404",
)
@pytest.mark.parametrize("which", ["unknown", "someone-elses"])
def test_an_unknown_or_foreign_message_is_a_404(
    customer: Customer, other_customer: Customer, which: str
) -> None:
    message_id = (
        NOT_FOUND_ID if which == "unknown" else other_customer.contact.send("Private", "x").id
    )

    assert customer.contact.get(message_id).status_code == 404


@pytest.mark.case("CON-024")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-042")
@pytest.mark.xfail(
    strict=True, reason="DEF-042 (candidate): any customer can reply to another customer's message"
)
def test_a_customer_cannot_reply_to_someone_elses_message(
    customer: Customer, other_customer: Customer, admin_contact: ContactApi
) -> None:
    theirs = other_customer.contact.send("Private", "their message")

    response = customer.contact.reply(theirs.id, {"message": "Intrusion"})

    assert 400 <= response.status_code < 500
    assert admin_contact.message(theirs.id).replies == []


@pytest.mark.case("CON-025")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-012")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-012: any logged-in customer can change the status of another customer's message",
)
def test_a_customer_cannot_change_the_status_of_someone_elses_message(
    customer: Customer, other_customer: Customer, admin_contact: ContactApi
) -> None:
    theirs = other_customer.contact.send("Private", "their message")

    response = customer.contact.set_status(theirs.id, "RESOLVED")

    assert 400 <= response.status_code < 500
    assert admin_contact.message(theirs.id).status == "NEW"


@pytest.mark.case("CON-026")
@pytest.mark.risk("low")
@pytest.mark.negative
@pytest.mark.defect("DEF-043")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-043 (candidate): changing the status of, or attaching a file to, a message that "
    "does not exist reports success",
)
@pytest.mark.parametrize("operation", ["status", "attachment"])
def test_changing_a_message_that_does_not_exist_is_a_404(
    admin_contact: ContactApi, operation: str
) -> None:
    if operation == "status":
        response = admin_contact.set_status(NOT_FOUND_ID, "RESOLVED")
    else:
        response = admin_contact.attach_file(NOT_FOUND_ID, filename="note.txt", content=b"")

    assert response.status_code == 404
