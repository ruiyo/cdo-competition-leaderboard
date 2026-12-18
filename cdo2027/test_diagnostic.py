import unittest, io, socket, ssl
from unittest.mock import Mock
from urllib.error import URLError, HTTPError
from client import Client, Diagnostic
from sync import detail
class SafeDiagnostics(unittest.TestCase):
    def test_network(self):
        for error,hint in [(URLError(socket.gaierror(-2,'secret')),'DNS_LOOKUP_FAILED'),
                           (ssl.SSLCertVerificationError(1,'secret'),'TLS_CERT_VERIFY_FAILED'),
                           (TimeoutError(),'TIMEOUT'),(ConnectionResetError(),'CONNECTION_RESET'),
                           (URLError('Tunnel connection failed: secret'),'PROXY_TUNNEL_FAILED')]:
            c=Client('secret');c.opener=Mock();c.opener.open.side_effect=error
            with self.assertRaises(Diagnostic) as exc:c.api('participants/?competition=1')
            self.assertEqual(detail(exc.exception),'participants '+hint)
    def test_400(self):
        c=Client('secret');c.opener=Mock()
        c.opener.open.side_effect=HTTPError('https://secret',400,'secret',{},io.BytesIO(b'{"phase":["secret"],"secret":"secret"}'))
        with self.assertRaises(Diagnostic) as exc:c.api('submissions/?phase=1')
        self.assertEqual(detail(exc.exception),'submissions HTTP 400 BAD_REQUEST fields=phase')
    def test_token(self):
        for token in ['Token secret','"secret"','{"token":"secret"}']:
            with self.assertRaises(Diagnostic) as exc:Client(token)
            self.assertNotIn('secret',str(exc.exception))
    def test_signed_url(self):
        c=Client('secret');c.opener=Mock();c.opener.open.side_effect=TimeoutError()
        with self.assertRaises(Diagnostic) as exc:c.request('https://example.invalid/a?sig=secret')
        self.assertEqual(detail(exc.exception),'score_archive TIMEOUT')
        self.assertFalse(c.opener.open.call_args.args[0].has_header('Authorization'))
