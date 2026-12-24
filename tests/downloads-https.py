#!/usr/bin/env python3
"""Local-only download contract: known bytes, explicit destination, verify TLS.

Pass binaries for the environment running the test. Running host tools verifies
reference semantics only; target Android runtime requires a device fixture.
"""
import argparse
import functools
import hashlib
import http.server
import pathlib
import os
import ssl
import subprocess
import tempfile
import threading

DATA = bytes(range(256)) * 64

class QuietServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request, address):
        # Trust rejection can close a connection during the handshake.
        import sys
        if not isinstance(sys.exception(), (BrokenPipeError, ConnectionResetError, ssl.SSLError)):
            super().handle_error(request, address)

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

def run(command, success):
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=25,
                            env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})
    if (result.returncode == 0) != success:
        raise AssertionError(f"Unexpected exit for {command[0]}: {result.returncode}: {result.stderr[-600:]!r}")

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--curl', default='curl')
    p.add_argument('--aria2c', default='aria2c')
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        cert, key = folder/'ca.pem', folder/'key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-keyout', str(key), '-out', str(cert), '-subj', '/CN=localhost',
                        '-addext', 'subjectAltName=IP:127.0.0.1', '-days', '1'],
                       check=True, capture_output=True)
        files = folder/'server'; files.mkdir()
        (files/'data.bin').write_bytes(DATA)
        output = folder/'out'; output.mkdir()
        server = QuietServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=str(files)))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        t = threading.Thread(target=server.serve_forever, daemon=True); t.start()
        url = f'https://127.0.0.1:{server.server_port}/data.bin'
        try:
            curl = [a.curl, '--disable', '--fail', '--silent', '--show-error', '--max-time', '10']
            aria = [a.aria2c, '--no-conf=true', '--enable-rpc=false', '--check-certificate=true',
                    '--max-tries=1', '--timeout=10', '--split=1', '--max-connection-per-server=1',
                    '--file-allocation=none', '--allow-overwrite=false', '--auto-file-renaming=false',
                    f'--dir={output}']
            # System trust must not accept the fixture's untrusted certificate.
            run(curl + ['--output', str(output/'untrusted-curl'), url], False)
            run(aria + ['--out=untrusted-aria', url], False)
            assert not (output/'untrusted-curl').exists()
            assert not (output/'untrusted-aria').exists() or (output/'untrusted-aria').stat().st_size == 0
            # Explicitly trusted test CA permits transfer of precisely the fixture bytes.
            run(curl + ['--cacert', str(cert), '--output', str(output/'curl.bin'), url], True)
            run(aria + [f'--ca-certificate={cert}', '--out=aria.bin', url], True)
            for name in ('curl.bin', 'aria.bin'):
                assert hashlib.sha256((output/name).read_bytes()).digest() == hashlib.sha256(DATA).digest()
        finally:
            server.shutdown(); server.server_close(); t.join(timeout=5)
    print('PASS local HTTPS download digest and untrusted-certificate rejection')
