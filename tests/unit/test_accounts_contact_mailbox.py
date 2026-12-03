import httpx
import pytest
import respx

from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.contact import ContactApi
from toolshop_api_tests.mailbox import MailCatcher, MailNotReceivedError
from toolshop_api_tests.users import UserApi

BASE_URL = "http://toolshop.test"
MAIL_URL = "http://mail.test"

USER = {"id": "u1", "first_name": "Ann", "last_name": "Lee", "email": "ann@example.test"}
MESSAGE = {"id": "m1", "subject": "S", "message": "M", "status": "NEW", "replies": []}


@pytest.fixture
def accounts() -> UserApi:
    return UserApi(ApiClient(BASE_URL))


@pytest.fixture
def contact() -> ContactApi:
    return ContactApi(ApiClient(BASE_URL))


@respx.mock
def test_account_requests_use_the_documented_paths_and_bodies(accounts: UserApi) -> None:
    routes = {
        "register": respx.post(f"{BASE_URL}/users/register").mock(
            return_value=httpx.Response(201, json=USER)
        ),
        "login": respx.post(f"{BASE_URL}/users/login").mock(
            return_value=httpx.Response(200, json={})
        ),
        "me": respx.get(f"{BASE_URL}/users/me").mock(return_value=httpx.Response(200, json=USER)),
        "get": respx.get(f"{BASE_URL}/users/u1").mock(return_value=httpx.Response(200, json={})),
        "list": respx.get(f"{BASE_URL}/users").mock(return_value=httpx.Response(200, json={})),
        "search": respx.get(f"{BASE_URL}/users/search").mock(
            return_value=httpx.Response(200, json={})
        ),
        "put": respx.put(f"{BASE_URL}/users/u1").mock(return_value=httpx.Response(200, json={})),
        "patch": respx.patch(f"{BASE_URL}/users/u1").mock(
            return_value=httpx.Response(200, json={})
        ),
        "refresh": respx.get(f"{BASE_URL}/users/refresh").mock(
            return_value=httpx.Response(200, json={})
        ),
        "logout": respx.get(f"{BASE_URL}/users/logout").mock(
            return_value=httpx.Response(200, json={})
        ),
    }

    accounts.register({"email": "a"})
    accounts.login("a@example.test", "pw")
    assert accounts.profile().id == "u1"
    accounts.get("u1")
    accounts.list_users()
    accounts.search("ann")
    accounts.update("u1", {"first_name": "A"})
    accounts.patch("u1", {"first_name": "B"})
    accounts.refresh()
    accounts.logout()

    assert all(route.called for route in routes.values())
    assert (
        routes["login"].calls.last.request.read() == b'{"email":"a@example.test","password":"pw"}'
    )
    assert routes["search"].calls.last.request.url.params["q"] == "ann"


@respx.mock
def test_change_password_omits_missing_fields_and_passes_custom_headers(
    accounts: UserApi,
) -> None:
    route = respx.post(f"{BASE_URL}/users/change-password").mock(
        return_value=httpx.Response(200, json={})
    )

    accounts.change_password("old", None, None, headers={"Accept": "*/*"})

    request = route.calls.last.request
    assert request.read() == b'{"current_password":"old"}'
    assert request.headers["Accept"] == "*/*"


@respx.mock
def test_forgot_password_sends_the_address_or_an_empty_body(accounts: UserApi) -> None:
    route = respx.post(f"{BASE_URL}/users/forgot-password").mock(
        return_value=httpx.Response(200, json={})
    )

    accounts.forgot_password("a@example.test")
    assert route.calls.last.request.read() == b'{"email":"a@example.test"}'
    accounts.forgot_password(None)
    assert route.calls.last.request.read() == b"{}"


@respx.mock
def test_contact_requests_use_the_documented_paths_and_bodies(contact: ContactApi) -> None:
    post = respx.post(f"{BASE_URL}/messages").mock(return_value=httpx.Response(200, json=MESSAGE))
    listing = respx.get(f"{BASE_URL}/messages").mock(
        return_value=httpx.Response(
            200,
            json={"current_page": 1, "last_page": 1, "total": 1, "data": [MESSAGE]},
        )
    )
    get = respx.get(f"{BASE_URL}/messages/m1").mock(return_value=httpx.Response(200, json=MESSAGE))
    reply = respx.post(f"{BASE_URL}/messages/m1/reply").mock(
        return_value=httpx.Response(201, json={})
    )
    status = respx.put(f"{BASE_URL}/messages/m1/status").mock(
        return_value=httpx.Response(200, json={})
    )

    assert contact.send("S", "M", name="N").id == "m1"
    assert contact.messages_page().data[0].id == "m1"
    assert contact.message("m1").status == "NEW"
    contact.reply("m1", {"message": "hi"})
    contact.set_status("m1", "RESOLVED")

    assert b'"name":"N"' in post.calls.last.request.read()
    assert listing.called
    assert get.called
    assert reply.called
    assert status.calls.last.request.read() == b'{"status":"RESOLVED"}'


@respx.mock
def test_attachments_are_sent_as_multipart_and_can_be_left_out(contact: ContactApi) -> None:
    route = respx.post(f"{BASE_URL}/messages/m1/attach-file").mock(
        return_value=httpx.Response(200, json={})
    )

    contact.attach_file("m1", filename="note.txt", content=b"")
    assert route.calls.last.request.headers["Content-Type"].startswith("multipart/form-data")
    contact.attach_nothing("m1")
    assert "multipart" not in route.calls.last.request.headers.get("Content-Type", "")


@respx.mock
def test_the_mailbox_returns_the_newest_matching_message_ignoring_case() -> None:
    respx.get(f"{MAIL_URL}/messages").mock(
        return_value=httpx.Response(
            200,
            json=[
                {"id": 1, "subject": "Contact", "recipients": ["<Ann@Example.test>"]},
                {"id": 2, "subject": "Register", "recipients": ["<ann@example.test>"]},
                {"id": 3, "subject": "Contact", "recipients": ["<ann@example.test>"]},
            ],
        )
    )

    with MailCatcher(MAIL_URL) as mailbox:
        found = mailbox.wait_for("ANN@example.test", "Contact")

    assert found.id == 3


@respx.mock
def test_the_mailbox_gives_up_with_a_clear_error_when_nothing_arrives() -> None:
    respx.get(f"{MAIL_URL}/messages").mock(return_value=httpx.Response(200, json=[]))

    with MailCatcher(MAIL_URL) as mailbox, pytest.raises(MailNotReceivedError, match="Contact"):
        mailbox.wait_for("ann@example.test", "Contact", wait_seconds=0)


@respx.mock
def test_the_mailbox_reads_the_plain_text_of_a_message() -> None:
    respx.get(f"{MAIL_URL}/messages").mock(
        return_value=httpx.Response(
            200, json=[{"id": 7, "subject": "Contact", "recipients": ["<a@example.test>"]}]
        )
    )
    respx.get(f"{MAIL_URL}/messages/7.plain").mock(return_value=httpx.Response(200, text="hello"))

    with MailCatcher(MAIL_URL) as mailbox:
        [message] = mailbox.messages()
        assert mailbox.plain_body(message) == "hello"


@respx.mock
def test_the_mailbox_keeps_polling_until_the_message_arrives() -> None:
    arrived = [{"id": 5, "subject": "Contact", "recipients": ["<a@example.test>"]}]
    respx.get(f"{MAIL_URL}/messages").mock(
        side_effect=[httpx.Response(200, json=[]), httpx.Response(200, json=arrived)]
    )

    with MailCatcher(MAIL_URL) as mailbox:
        found = mailbox.wait_for("a@example.test", "Contact", wait_seconds=5, poll_seconds=0)

    assert found.id == 5
