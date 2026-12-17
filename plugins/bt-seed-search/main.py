"""Solen search adapter for this project's public torrent indexes."""
from __future__ import annotations

import html
import concurrent.futures
import http.client
import ipaddress
import json
import re
import socket
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Mapping

from solen_plugin import Context, Plugin, fail

plugin = Plugin.from_manifest(Path(__file__).with_name("plugin.json"))
TRACKERS = ("udp://tracker.opentrackr.org:1337/announce", "udp://open.stealth.si:80/announce", "udp://tracker.torrent.eu.org:451/announce")

def setting(ctx: Context, key: str, default: str) -> str:
    value = ctx.settings.get(key, default)
    return str(value).strip() if value is not None else default

def recv_exact(sock: socket.socket, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        chunk = sock.recv(size - len(chunks))
        if not chunk:
            raise OSError("Unexpected EOF during SOCKS5 negotiation")
        chunks.extend(chunk)
    return bytes(chunks)

def socks5_connect(proxy_url: str, host: str, port: int, timeout: float | None) -> socket.socket:
    proxy = urllib.parse.urlsplit(proxy_url)
    if not proxy.hostname or proxy.scheme.lower() not in ("socks5", "socks5h"):
        raise ValueError("Invalid SOCKS5 proxy URL")
    sock = socket.create_connection((proxy.hostname, proxy.port or 1080), timeout=timeout)
    try:
        username = urllib.parse.unquote(proxy.username) if proxy.username is not None else None
        password = urllib.parse.unquote(proxy.password) if proxy.password is not None else None
        methods = b"\x00\x02" if username is not None or password is not None else b"\x00"
        sock.sendall(b"\x05" + bytes([len(methods)]) + methods)
        hello = recv_exact(sock, 2)
        if len(hello) != 2 or hello[0] != 5 or hello[1] == 255:
            raise OSError("SOCKS5 proxy rejected authentication methods")
        if hello[1] == 2:
            user_bytes = (username or "").encode("utf-8")
            pass_bytes = (password or "").encode("utf-8")
            if not user_bytes or len(user_bytes) > 255 or len(pass_bytes) > 255:
                raise ValueError("SOCKS5 credentials must be 1–255 UTF-8 bytes")
            sock.sendall(b"\x01" + bytes([len(user_bytes)]) + user_bytes + bytes([len(pass_bytes)]) + pass_bytes)
            auth = recv_exact(sock, 2)
            if len(auth) != 2 or auth != b"\x01\x00":
                raise OSError("SOCKS5 proxy authentication failed")
        elif hello[1] != 0:
            raise OSError("SOCKS5 proxy selected an unsupported authentication method")
        target_host = host.strip("[]")
        try:
            address = ipaddress.ip_address(target_host)
        except ValueError:
            if proxy.scheme.lower() == "socks5":
                resolved = socket.getaddrinfo(target_host, port, type=socket.SOCK_STREAM)[0][4][0]
                address = ipaddress.ip_address(resolved)
                address_field = (b"\x04" if address.version == 6 else b"\x01") + address.packed
            else:
                domain = target_host.encode("idna")
                if not domain or len(domain) > 255:
                    raise ValueError("Invalid SOCKS5 destination hostname") from None
                address_field = b"\x03" + bytes([len(domain)]) + domain
        else:
            address_field = (b"\x04" if address.version == 6 else b"\x01") + address.packed
        sock.sendall(b"\x05\x01\x00" + address_field + port.to_bytes(2, "big"))
        response = recv_exact(sock, 4)
        if len(response) != 4 or response[0] != 5 or response[1] != 0:
            code = response[1] if len(response) > 1 else "unknown"
            raise OSError(f"SOCKS5 connection failed (code {code})")
        address_lengths = {1: 4, 4: 16}
        atyp = response[3]
        if atyp == 3:
            length = recv_exact(sock, 1)
            address_length = length[0]
        else:
            address_length = address_lengths.get(atyp, 0)
        remaining = address_length + 2
        while remaining:
            chunk = recv_exact(sock, remaining)
            remaining -= len(chunk)
        return sock
    except Exception:
        sock.close()
        raise

class Socks5HTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, proxy_url: str, **kwargs: object) -> None:
        self.proxy_url = proxy_url
        super().__init__(host, **kwargs)

    def connect(self) -> None:
        self.sock = socks5_connect(self.proxy_url, self.host, self.port, self.timeout)
        if self._tunnel_host:
            self._tunnel()

class Socks5HTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, proxy_url: str, **kwargs: object) -> None:
        self.proxy_url = proxy_url
        super().__init__(host, **kwargs)

    def connect(self) -> None:
        sock = socks5_connect(self.proxy_url, self.host, self.port, self.timeout)
        if self._tunnel_host:
            self._tunnel()
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)

class Socks5HTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, proxy_url: str) -> None:
        super().__init__()
        self.proxy_url = proxy_url

    def http_open(self, request: urllib.request.Request):
        return self.do_open(lambda host, **kwargs: Socks5HTTPConnection(host, self.proxy_url, **kwargs), request)

class Socks5HTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, proxy_url: str) -> None:
        super().__init__()
        self.proxy_url = proxy_url

    def https_open(self, request: urllib.request.Request):
        return self.do_open(lambda host, **kwargs: Socks5HTTPSConnection(host, self.proxy_url, context=self._context, check_hostname=self._check_hostname, **kwargs), request)

def fetch(url: str, ctx: Context, timeout: float, accept: str = "*/*") -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; BTSeedSearch/1.0)", "Accept": accept})
    proxy = ctx.proxy.strip()
    if not proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    elif urllib.parse.urlsplit(proxy).scheme.lower() in ("socks5", "socks5h"):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Socks5HTTPHandler(proxy), Socks5HTTPSHandler(proxy))
    elif urllib.parse.urlsplit(proxy).scheme.lower() in ("http", "https"):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    else:
        raise ValueError("Proxy must use HTTP, HTTPS, SOCKS5, or SOCKS5H")
    with opener.open(request, timeout=timeout) as response:
        body = response.read(8 * 1024 * 1024 + 1)
    if len(body) > 8 * 1024 * 1024: raise ValueError("response exceeds 8 MiB")
    return body

def magnet(infohash: str, title: str) -> str:
    return "magnet:?xt=urn:btih:" + infohash + "&dn=" + urllib.parse.quote(title) + "".join("&tr=" + urllib.parse.quote(t, safe="") for t in TRACKERS)

def item(infohash: str, title: str, size: int = 0, seeders: int = 0) -> dict[str, object]:
    # Solen SearchItem: title, url, size, duration, uploader, published_at.
    return {"title": title or infohash, "url": magnet(infohash, title), "size": max(0, size), "_seeders": max(0, seeders), "_hash": infohash}

def size_bytes(value: object) -> int:
    match = re.match(r"^\s*([\d.]+)\s*([kmgt]?i?b)?\s*$", str(value or ""), re.I)
    if not match: return 0
    power = {"b":0,"kb":1,"kib":1,"mb":2,"mib":2,"gb":3,"gib":3,"tb":4,"tib":4}.get((match.group(2) or "b").lower(), 0)
    return int(float(match.group(1)) * 1024 ** power)

def apibay(query: str, ctx: Context, timeout: float) -> list[dict[str, object]]:
    base = setting(ctx, "apibay_base", "https://apibay.org").rstrip("/")
    data = json.loads(fetch(f"{base}/q.php?q={urllib.parse.quote(query)}&cat=0", ctx, timeout, "application/json"))
    out = []
    for row in data if isinstance(data, list) else []:
        h = str(row.get("info_hash", "")).lower()
        if re.fullmatch(r"[a-f0-9]{40}", h) and h != "0" * 40:
            out.append(item(h, str(row.get("name") or h), int(row.get("size") or 0), int(row.get("seeders") or 0)))
    return out

def nyaa(query: str, ctx: Context, timeout: float) -> list[dict[str, object]]:
    base = setting(ctx, "nyaa_base", "https://nyaa.si").rstrip("/")
    root = ET.fromstring(fetch(f"{base}/?page=rss&q={urllib.parse.quote(query)}&c=0_0&f=0", ctx, timeout, "application/rss+xml, application/xml"))
    out = []
    for entry in root.findall(".//item"):
        fields = {node.tag.split("}")[-1]: node.text or "" for node in entry}
        h = fields.get("infoHash", "").lower()
        if re.fullmatch(r"[a-f0-9]{40}", h): out.append(item(h, fields.get("title") or h, size_bytes(fields.get("size")), int(fields.get("seeders") or 0)))
    return out

def solidtorrents(query: str, ctx: Context, timeout: float) -> list[dict[str, object]]:
    base = setting(ctx, "solidtorrents_base", "https://solidtorrents.net").rstrip("/")
    data = json.loads(fetch(f"{base}/api/v1/search?q={urllib.parse.quote(query)}&category=all&sort=seeders", ctx, timeout, "application/json"))
    out = []
    for row in data.get("results", []) if isinstance(data, dict) else []:
        h = str(row.get("infohash", "")).lower()
        if re.fullmatch(r"[a-f0-9]{40}", h): out.append(item(h, str(row.get("title") or h), int(row.get("size") or 0), int((row.get("swarm") or {}).get("seeders") or 0)))
    return out

def cilisousuo(query: str, ctx: Context, timeout: float) -> list[dict[str, object]]:
    base = setting(ctx, "cilisousuo_base", "https://cilisousuo.cc").rstrip("/")
    listing = fetch(f"{base}/search?q={urllib.parse.quote(query)}", ctx, timeout, "text/html").decode("utf-8", "replace")
    def detail_item(block: str) -> dict[str, object] | None:
        ctx.check_cancelled()
        code = re.search(r'href="/magnet/([^"]+)"', block)
        if not code: return None
        try:
            detail = fetch(base + "/magnet/" + code.group(1), ctx, min(timeout, 8), "text/html").decode("utf-8", "replace")
        except (OSError, ValueError):
            return None
        match = re.search(r"xt=urn:btih:([a-f0-9]{40})", detail, re.I)
        if not match: return None
        def field(name: str) -> str:
            found = re.search(rf'<div class="{name}">([\s\S]*?)</div>', block, re.I)
            return html.unescape(re.sub(r"<[^>]+>", "", found.group(1))).strip() if found else ""
        title = field("result-title") or field("filename") or match.group(1)
        return item(match.group(1).lower(), title, size_bytes(field("size")))
    blocks = re.findall(r'<li class="item">([\s\S]*?)</li>', listing, re.I)[:24]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        return [row for row in pool.map(detail_item, blocks) if row is not None]

PROVIDERS = {"apibay": apibay, "nyaa": nyaa, "solidtorrents": solidtorrents, "cilisousuo": cilisousuo}

@plugin.on_hello
def hello(_ctx: Context) -> None:
    return None

@plugin.on("search")
def search(ctx: Context, req: Mapping[str, object]) -> Mapping[str, object]:
    query = str(req.get("query") or "").strip()
    if not query: fail("unsupported", "Search query is empty")
    try: timeout = max(1.0, min(float(setting(ctx, "timeout_seconds", "12") or 12), 60.0))
    except ValueError: timeout = 12.0
    chosen = setting(ctx, "providers", ",".join(PROVIDERS))
    selected = list(dict.fromkeys(name.strip() for name in chosen.split(",") if name.strip() in PROVIDERS))
    if not selected: fail("unsupported", "No valid search providers configured")
    try: page = max(1, int(req.get("page") or 1))
    except (ValueError, TypeError): fail("unsupported", "Invalid page number")
    results: dict[str, dict[str, object]] = {}
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(selected)) as pool:
        futures = {name: pool.submit(PROVIDERS[name], query, ctx, timeout) for name in selected}
        for name, future in futures.items():
            ctx.check_cancelled()
            try:
                for row in future.result():
                    key = str(row["_hash"])
                    current = results.get(key)
                    if current is None or (row["_seeders"], row["size"]) > (current["_seeders"], current["size"]): results[key] = row
            except Exception:
                errors.append(name)
    # An empty successful provider means no matches, not a network failure.
    if len(errors) == len(selected): fail("network", "Search providers unavailable: " + ", ".join(errors))
    ordered = sorted(results.values(), key=lambda row: (row["_seeders"], row["size"], row["_hash"]), reverse=True)
    start = (page - 1) * 100
    return {"items": [{key: row[key] for key in ("title", "url", "size")} for row in ordered[start:start + 100]], "has_more": len(ordered) > start + 100}

if __name__ == "__main__":
    plugin.run()
