import ssl

try:
    from unittest.mock import Mock
except ImportError:
    from mock import Mock

from dataplicity.m2m.wsclient import WSClient


def test_router_websocket_verifies_server_identity(monkeypatch):
    def check_tls_options(context, sock, server_hostname):
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname
        assert server_hostname == "router.example"
        return sock

    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", check_tls_options)
    websocket = WSClient(Mock(), "wss://router.example/m2m/", Mock()).websocket
    events = websocket.connect()
    try:
        expected_socket = object()
        assert websocket.session._wrap_socket(expected_socket, "router.example") is expected_socket
    finally:
        events.close()
