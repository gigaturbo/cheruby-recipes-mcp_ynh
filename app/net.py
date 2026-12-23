"""What the web tools may reach: public addresses over HTTP and HTTPS, nothing else.

install() replaces urllib's global opener, so every urlopen() of move.py goes
through here unchanged. Each connection, redirects included, goes to a public
IPv4 address the name resolved to, chosen before connecting, and the peer is
checked again once connected: a name resolving to loopback or the LAN is
refused before any byte is sent. IPv4 only: the unit refuses IPv6, and an
IPv6 address tried first would hang until the timeout. Bodies are capped at
LIMIT bytes and DEADLINE seconds.
"""
import http.client
import io
import ipaddress
import socket
import time
import urllib.request

LIMIT = 20 * 2**20
DEADLINE = 30  # seconds per response, headers to last byte


class Refused(OSError):
    pass


def public(address):
    """True for an address on the public internet. IPv4-mapped IPv6 is judged by its IPv4."""
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def opened(conn):
    """A TCP socket to a public IPv4 address of the connection's host, its peer checked once connected."""
    found = socket.getaddrinfo(conn.host, conn.port, socket.AF_INET, socket.SOCK_STREAM)
    allowed = [a[4] for a in found if public(a[4][0])]
    if not allowed:
        raise Refused(f"adresse non publique refusée ({conn.host})")
    for n, address in enumerate(allowed):
        try:
            sock = socket.create_connection(address, conn.timeout)
            break
        except OSError:
            if n == len(allowed) - 1:
                raise
    if not public(sock.getpeername()[0]):
        sock.close()
        raise Refused(f"adresse non publique refusée ({conn.host})")
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return sock


class Deadline(io.RawIOBase):
    """A socket's reads, all ended DEADLINE seconds after the response began.

    urllib's timeout restarts at every read, so a site sending a byte now and
    then would hold the call open: each read waits only for the time left.
    """

    def __init__(self, raw, sock):
        self.raw, self.sock, self.end = raw, sock, time.monotonic() + DEADLINE

    def readable(self):
        return True

    def readinto(self, b):
        left = self.end - time.monotonic()
        if left <= 0:
            raise TimeoutError(f"réponse de plus de {DEADLINE} s")
        self.sock.settimeout(left)
        return self.raw.readinto(b)

    def close(self):
        self.raw.close()
        super().close()


class Capped(http.client.HTTPResponse):
    """A response that stops once LIMIT bytes were read, or DEADLINE seconds have passed."""

    def __init__(self, sock, *args, **kwargs):
        super().__init__(sock, *args, **kwargs)
        # The socket file HTTPResponse made, kept: urllib closes the socket
        # itself as soon as the headers are in, and this keeps it open.
        self.fp = io.BufferedReader(Deadline(self.fp.detach(), sock))

    def read(self, amt=None):
        data = super().read(LIMIT + 1 if amt is None else amt)
        self._taken = getattr(self, "_taken", 0) + len(data)
        if self._taken > LIMIT:
            self.close()
            raise Refused(f"réponse de plus de {LIMIT // 2**20} Mo")
        return data


class HTTP(http.client.HTTPConnection):
    response_class = Capped

    def connect(self):
        self.sock = opened(self)


class HTTPS(http.client.HTTPSConnection):
    response_class = Capped

    def connect(self):
        self.sock = self._context.wrap_socket(opened(self), server_hostname=self.host)


class HTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(HTTP, req)


class HTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(HTTPS, req, context=self._context)


def install():
    """HTTP and HTTPS only: no file:, ftp: or data: handler, no proxy from the environment."""
    o = urllib.request.OpenerDirector()
    for h in (HTTPHandler(), HTTPSHandler(), urllib.request.HTTPRedirectHandler(),
              urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPErrorProcessor()):
        o.add_handler(h)
    urllib.request.install_opener(o)
