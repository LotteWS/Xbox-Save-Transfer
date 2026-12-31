from __future__ import annotations

import pytest

from tests.storage import Desktop, Service, SimCloud


@pytest.fixture
def service(tmp_path):
    client = Service(tmp_path, "demo")
    client.open_game(next(iter(client.games)))
    client.scan()
    try:
        yield client
    finally:
        client.close()


@pytest.fixture
def slots(service):
    return [item["id"] for item in service.session.slots]


@pytest.fixture
def cloud(service):
    disk = SimCloud(service.game, service.data / "simulation")
    service.backend = lambda g: disk
    try:
        yield disk
    finally:
        disk.hook = None
        disk.close()


@pytest.fixture
def app(tmp_path, monkeypatch):
    instance = Desktop(tmp_path, "demo")

    def offline(*args, **kwargs):
        raise AssertionError("A demo test attempted external I/O")

    monkeypatch.setattr(instance._covers, "get", offline)
    monkeypatch.setattr("xbox_transfer.gateway.Pipe.connect", offline)
    try:
        yield instance
    finally:
        instance._close()
