"""What the web tools may reach: public addresses over HTTP and HTTPS, nothing else.

install() replaces urllib's global opener, so every urlopen() of move.py goes
through here unchanged. Each connection, redirects included, goes to a public
IPv4 address the name resolved to, chosen before connecting, and the peer is
checked again once connected: a name resolving to loopback or the LAN is
refused before any byte is sent. IPv4 only: the unit refuses IPv6, and an
IPv6 address tried first would hang until the timeout. Bodies are capped at
LIMIT bytes.
"""
import http.client
import ipaddress
import socket
import urllib.request

LIMIT = 20 * 2**20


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


class Capped(http.client.HTTPResponse):
    """A response that stops once LIMIT bytes were read."""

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
