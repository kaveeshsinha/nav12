"""Client address used for rate limiting.

Render terminates traffic at its Cloudflare edge and load balancer, so
request.remote_addr is a shared proxy address for every visitor. Render sends
the visitor address in the True-Client-IP header, which the edge overwrites.

CLIENT_IP_HEADER selects the trusted header. In production it defaults to
True-Client-IP; set CLIENT_IP_HEADER=none to use the socket address only (for
example on a host without a trusted edge). Development never trusts headers
unless CLIENT_IP_HEADER is set explicitly.
"""
import ipaddress
import os

from flask import current_app, request


def configured_header(production, environ=None):
    value = (environ if environ is not None else os.environ).get('CLIENT_IP_HEADER')
    if value is None:
        return 'True-Client-IP' if production else ''
    value = value.strip()
    return '' if value.lower() in {'', 'none', 'off'} else value


def client_address():
    header = current_app.config.get('CLIENT_IP_HEADER', '')
    if header:
        candidate = request.headers.get(header, '').split(',')[0].strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return request.remote_addr or 'unknown'
