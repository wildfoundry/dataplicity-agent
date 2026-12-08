import threading

try:
    from unittest.mock import MagicMock, Mock
except ImportError:
    from mock import MagicMock, Mock

from dataplicity.client import Client
from dataplicity.m2m import wsclient


def test_shutdown_wakes_the_websocket_retry_loop(monkeypatch):
    manager = Mock()
    socket_client = wsclient.WSClient(manager, "ws://127.0.0.1:1/", Mock())
    socket_client.websocket = MagicMock()
    backoff_started = threading.Event()

    def wait_until_shutdown(websocket, ping_timeout=None, exit_event=None):
        backoff_started.set()
        exit_event.wait(5)
        return iter(())

    persist = Mock(side_effect=wait_until_shutdown)
    monkeypatch.setattr(wsclient, "persist", persist)
    client = Client.__new__(Client)
    client.port_forward = Mock()
    client.port_forward.close_event = threading.Event()
    client.m2m = manager
    manager.close.side_effect = socket_client.close

    socket_client.start()
    try:
        assert backoff_started.wait(2)
        client.close()
        socket_client.join(2)

        assert client.port_forward.close_event.is_set()
        manager.close.assert_called_once_with()
        socket_client.websocket.session.close.assert_called_once_with()
        manager.on_client_close.assert_called_once_with()
        assert socket_client.is_closed
        assert not socket_client.is_alive()
        assert persist.call_args[1]["ping_timeout"] == 90
        assert persist.call_args[1]["exit_event"].is_set()
    finally:
        socket_client.close()
        socket_client.join(5)


def test_shutdown_before_start_does_not_connect(monkeypatch):
    manager = Mock()
    socket_client = wsclient.WSClient(manager, "ws://127.0.0.1:1/", Mock())
    persist = Mock()
    monkeypatch.setattr(wsclient, "persist", persist)

    socket_client.close()
    socket_client.run()

    assert not persist.called
    manager.on_client_close.assert_called_once_with()


def test_disconnect_releases_callbacks_and_allows_channel_numbers_to_be_reused():
    socket_client = wsclient.WSClient(Mock(), "ws://127.0.0.1:1/", Mock())
    callback = Mock()
    socket_client.add_callback("request", callback)
    old_channel = socket_client.get_channel(1)

    socket_client.on_disconnected()
    socket_client.on_disconnected()

    callback.assert_called_once_with(None)
    assert old_channel.is_closed
    assert not socket_client.get_channel(1).is_closed
