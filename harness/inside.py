"""Runs inside the sandbox: offer the proxy's Unix socket on 127.0.0.1:8080, then run the tool."""
import socket
import subprocess
import sys
import threading

SOCKET = "/run/harness/model.sock"


def pipe(source, sink):
    try:
        while data := source.recv(65536):
            sink.sendall(data)
        sink.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def serve(listener):
    while True:
        client, _ = listener.accept()
        upstream = socket.socket(socket.AF_UNIX)
        try:
            upstream.connect(SOCKET)
        except OSError:
            client.close()
            continue
        for pair in ((client, upstream), (upstream, client)):
            threading.Thread(target=pipe, args=pair, daemon=True).start()


listener = socket.create_server(("127.0.0.1", 8080))
threading.Thread(target=serve, args=(listener,), daemon=True).start()
sys.exit(subprocess.run(sys.argv[1:], stdin=subprocess.DEVNULL).returncode)
