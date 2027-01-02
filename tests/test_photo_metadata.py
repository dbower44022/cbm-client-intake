"""A picture is stored and served without its hidden details (#88): where it was
taken, with what, and when. Every road a photo takes is asked here."""

from __future__ import annotations

import base64

import pytest

from core import inline_images, photo_metadata
from core.espo import EspoError
from tests import pictures as pic

PHONE = {"image/jpeg": pic.phone_jpeg(), "image/png": pic.phone_png(),
         "image/webp": pic.phone_webp(), "image/gif": pic.PHONE_GIF}
PLAIN = {"image/jpeg": pic.JPEG, "image/png": pic.PNG, "image/webp": pic.WEBP, "image/gif": pic.GIF}


def tells(data: bytes) -> list[bytes]:
    return [s for s in pic.SECRETS if s in data]


@pytest.mark.parametrize("kind", PHONE)
def test_nothing_hidden_is_left_and_the_picture_is_untouched(kind):
    assert tells(PHONE[kind])
    data, said = photo_metadata.clean(PHONE[kind])
    assert said == kind and tells(data) == []
    assert photo_metadata.clean(PLAIN[kind]) == (PLAIN[kind], kind)
    assert photo_metadata.clean(data)[0] == data


@pytest.mark.parametrize("make, block", [
    (pic.phone_jpeg, b"Exif\x00\x00"), (pic.phone_png, b"eXIf"), (pic.phone_webp, b"EXIF")])
@pytest.mark.parametrize("turn", range(1, 9))
def test_the_picture_stays_the_right_way_up(make, block, turn):
    data, _ = photo_metadata.clean(make(turn))
    only = photo_metadata._only_orientation(turn)
    assert (only in data and data.count(block) == 1) if turn != 1 else block not in data


@pytest.mark.parametrize("data", [
    b"", b"not a picture", b"\xff\xd8\xff", pic.phone_jpeg()[:60], pic.phone_png()[:70],
    pic.phone_webp()[:40], pic.PHONE_GIF[:30], b"<svg xmlns='x'/>",
    b"\x00\x00\x00\x18ftypheic" + pic.phone_tiff()])
def test_a_picture_that_cannot_be_read_is_never_passed_on(data):
    with pytest.raises(photo_metadata.UnreadablePicture):
        photo_metadata.clean(data)
    assert photo_metadata.for_serving((data, "image/jpeg"), "a1") is None


def test_a_file_made_to_be_slow_is_read_as_fast_as_any_other():
    """Five megabytes of fill bytes in a JPEG's scan took the square of their
    number: hours, with every other request waiting."""
    import time

    run = pic.JPEG[:-2] + b"\xff" * 5_000_000
    began = time.monotonic()
    assert photo_metadata.clean(run + b"\x00\xff\xd9") == (run + b"\x00\xff\xd9", "image/jpeg")
    data, _ = photo_metadata.clean(run + b"\xfe\x00\x08SECRET\xff\xd9")
    assert b"SECRET" not in data
    assert time.monotonic() - began < 10


class Crm:
    """A CRM holding one stored picture, for every road that serves it."""

    def __init__(self, data: bytes = PHONE["image/jpeg"]):
        self.data, self.uploads, self.updates = data, [], []

    async def download_attachment(self, attachment_id):
        return self.data, "image/jpeg"

    async def upload_attachment(self, **kw):
        self.uploads.append(base64.b64decode(kw["data_base64"]))
        return "new"

    async def get(self, entity, record_id, select=None):
        return {"id": record_id, "profilePhotoId": "a1", "eventGraphicId": "a1", "photoId": "a1"}

    async def update(self, entity, record_id, payload):
        self.updates.append(payload)
        return payload


@pytest.fixture
def roads(monkeypatch):
    """Each road that serves a stored picture: a call answering it, or None."""
    from fastapi import HTTPException

    from assignments import router as assign
    from directory import service as directory
    from events import service as events
    from mentoradmin import router as mentors
    from mentorprofile import service as profile

    async def me(client, user_id):
        return "m1"

    async def entry(client, event_id, entry_id):
        return {"id": entry_id, "photoId": "a1"}

    async def by_slug(client, slug):
        return {"id": "e1", "eventGraphicId": "a1"}

    monkeypatch.setattr(profile, "_own", me)
    monkeypatch.setattr(events, "_presenter_on_event", entry)
    monkeypatch.setattr(events, "get_by_slug", by_slug)

    def through(module, call):
        async def go(crm):
            monkeypatch.setattr(module, "_require_user", lambda request: {})
            monkeypatch.setattr(module, "client_for", lambda settings, user: crm)
            try:
                return (await call()).body
            except HTTPException as exc:
                assert exc.status_code == 404
                return None
        return go

    def first(call):
        async def go(crm):
            found = await call(crm)
            return found and found[0]
        return go

    return {
        "my profile": first(lambda c: profile.get_own_photo(c, "u1")),
        "directory": first(lambda c: directory.mentor_photo(c, "m1")),
        "presenter": first(lambda c: events.get_presenter_photo(c, "e1", "p1")),
        "event graphic, staff": first(lambda c: events.get_event_graphic(c, "e1")),
        "event graphic, public": first(lambda c: events.get_published_graphic(c, "talk")),
        "mentor administration": through(mentors, lambda: mentors.mentor_photo("m1", None)),
        "client administration": through(assign, lambda: assign.mentor_photo("m1", None)),
    }


async def test_every_road_serves_the_cleaned_picture_or_none(roads):
    for name, road in roads.items():
        served = await road(Crm())
        assert served and tells(served) == [], name
        assert await road(Crm(b"broken" + pic.phone_tiff())) is None, name


async def test_every_upload_is_cleaned_and_an_unreadable_one_is_refused(roads):
    from events import service as events
    from mentorprofile import service as profile

    sent = dict(filename="me.jpg", content_type="image/jpeg")
    uploads = [
        lambda c, d: profile.set_own_photo(c, "u1", data_base64=d, **sent),
        lambda c, d: events.set_presenter_photo(c, "e1", "p1", data_base64=d, **sent),
        lambda c, d: events.set_event_graphic(c, "e1", data_base64=d, **sent),
        lambda c, d: inline_images.upload_inline_image(
            c, data_base64=d, related_type="X", field="f", allowed_fields={"f"}, **sent),
    ]
    for upload in uploads:
        crm = Crm()
        await upload(crm, pic.b64(PHONE["image/jpeg"]))
        assert len(crm.uploads) == 1 and tells(crm.uploads[0]) == []
        crm = Crm()
        with pytest.raises(Exception) as refused:
            await upload(crm, pic.b64(b"broken"))
        assert str(refused.value) == photo_metadata.UNREADABLE and crm.uploads == []


async def test_a_mentors_photo_copied_onto_an_event_is_cleaned():
    from events import service as events

    crm = Crm()
    assert await events._copy_photo(crm, "a1", tag="x") == "new"
    assert tells(crm.uploads[0]) == []
    assert await events._copy_photo(Crm(b"broken"), "a1", tag="x") is None


async def test_a_picture_inside_text_is_cleaned_or_refused():
    data, kind = await inline_images.fetch_inline_image(Crm(), "a1")
    assert kind == "image/jpeg" and tells(data) == []
    with pytest.raises(EspoError):
        await inline_images.fetch_inline_image(Crm(b"broken"), "a1")


def test_the_websites_own_images_are_cleaned_as_they_are_stored():
    from website import images

    data, kind = images.decode(pic.b64(PHONE["image/jpeg"]))
    assert kind == "image/jpeg" and tells(data) == []
    with pytest.raises(images.ImageError):
        images.decode(pic.b64(b"\xff\xd8\xffbroken"))
