"""Async client for local Envoy endpoints and Enphase token services."""
# pylint: disable=too-many-instance-attributes,too-many-arguments
# pylint: disable=too-many-positional-arguments,too-many-locals
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import secrets
from typing import Any
from urllib.parse import urlsplit

import aiohttp

from .helpers import parse_info


class EnvoyApiError(Exception):
    """Raised when an Envoy request fails."""


class EnvoyAuthenticationError(EnvoyApiError):
    """Raised when Envoy or Enlighten authentication fails."""


class EnvoyApi:
    """Communicate with an Enphase Envoy."""

    def __init__(
        self, session: aiohttp.ClientSession, host: str, username: str = "",
        password: str = "", use_https: bool = False, verify_ssl: bool = False,
        battery_installed: bool = False,
    ) -> None:
        parsed = urlsplit(host if "://" in host else f"//{host}")
        if not parsed.hostname or parsed.path not in ("", "/"):
            raise ValueError("Enter an Envoy hostname or IP address without a URL path")
        self.host = parsed.hostname
        self.port = parsed.port
        self.username = username
        self.password = password
        self.preferred_scheme = "https" if use_https or parsed.scheme == "https" else "http"
        self.scheme = self.preferred_scheme
        self.verify_ssl = verify_ssl
        self.battery_installed = battery_installed
        self.session = session
        self.info: dict[str, Any] = {}
        self.token: str | None = None

    @property
    def base_url(self) -> str:
        """Return the active Envoy base URL."""
        port = f":{self.port}" if self.port else ""
        return f"{self.scheme}://{self.host}{port}"

    def _ssl_argument(self) -> bool | None:
        return None if self.verify_ssl else False

    async def async_get_info(self) -> dict[str, Any]:
        """Read /info and try the alternate scheme if needed."""
        errors = []
        schemes = [self.preferred_scheme, "http" if self.preferred_scheme == "https" else "https"]
        for scheme in schemes:
            port = f":{self.port}" if self.port else ""
            url = f"{scheme}://{self.host}{port}/info"
            try:
                async with self.session.get(
                    url, timeout=aiohttp.ClientTimeout(total=10), ssl=self._ssl_argument()
                ) as response:
                    if response.status != 200:
                        errors.append(f"{scheme}: HTTP {response.status}")
                        continue
                    self.info = parse_info(await response.text())
                    self.scheme = scheme
                    return self.info
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
                errors.append(f"{scheme}: {err}")
        raise EnvoyApiError("Unable to read Envoy /info (" + "; ".join(errors) + ")")

    async def async_generate_token(self) -> str:
        """Obtain a local Envoy bearer token through Enlighten."""
        if not self.username or not self.password:
            raise EnvoyAuthenticationError("Enlighten credentials are required for firmware 7/8")
        try:
            async with self.session.post(
                "https://enlighten.enphaseenergy.com/login/login.json",
                data={"user[email]": self.username, "user[password]": self.password},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as response:
                if response.status != 200:
                    message = f"Enlighten login failed: HTTP {response.status}"
                    raise EnvoyAuthenticationError(message)
                login_data = await response.json(content_type=None)
            session_id = login_data.get("session_id")
            if not session_id:
                raise EnvoyAuthenticationError("Enlighten did not return a session ID")
            async with self.session.post(
                "https://entrez.enphaseenergy.com/tokens",
                json={
                    "session_id": session_id,
                    "serial_num": self.info["serial"],
                    "username": self.username,
                },
                timeout=aiohttp.ClientTimeout(total=20),
            ) as response:
                if response.status != 200:
                    message = f"Envoy token request failed: HTTP {response.status}"
                    raise EnvoyAuthenticationError(message)
                token = (await response.text()).strip()
            if not token:
                raise EnvoyAuthenticationError("Enphase returned an empty token")
            self.token = token
            return token
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            if isinstance(err, EnvoyAuthenticationError):
                raise
            raise EnvoyAuthenticationError(f"Enlighten authentication failed: {err}") from err

    async def async_authenticate(self) -> None:
        """Authenticate when the Envoy firmware requires a bearer token."""
        if self.info.get("firmware") != 5 and not self.token:
            await self.async_generate_token()

    @staticmethod
    def _digest_header(method: str, uri: str, challenge: str, username: str, password: str) -> str:
        """Build an RFC 2617 HTTP Digest Authorization header."""
        values = {
            key.lower(): (quoted if quoted != "" else bare)
            for key, quoted, bare in re.findall(r'(\w+)=(?:"([^"]*)"|([^,\s]+))', challenge)
        }
        realm, nonce = values.get("realm", ""), values.get("nonce", "")
        if not realm or not nonce:
            raise EnvoyAuthenticationError("Envoy returned an invalid digest challenge")
        algorithm = values.get("algorithm", "MD5").upper()
        if algorithm not in ("MD5", "MD5-SESS"):
            raise EnvoyAuthenticationError(f"Unsupported digest algorithm: {algorithm}")
        qop_values = [item.strip() for item in values.get("qop", "auth").split(",")]
        if "auth" not in qop_values:
            raise EnvoyAuthenticationError("Envoy digest challenge does not support qop=auth")
        qop, nc, cnonce = "auth", "00000001", secrets.token_hex(12)
        ha1 = hashlib.md5(f"{username}:{realm}:{password}".encode()).hexdigest()
        if algorithm == "MD5-SESS":
            ha1 = hashlib.md5(f"{ha1}:{nonce}:{cnonce}".encode()).hexdigest()
        ha2 = hashlib.md5(f"{method}:{uri}".encode()).hexdigest()
        digest = hashlib.md5(f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}".encode()).hexdigest()
        fields = [
            f'username="{username}"', f'realm="{realm}"', f'nonce="{nonce}"',
            f'uri="{uri}"', f'response="{digest}"', f"algorithm={algorithm}",
            f"qop={qop}", f"nc={nc}", f'cnonce="{cnonce}"',
        ]
        if values.get("opaque"):
            fields.append(f'opaque="{values["opaque"]}"')
        return "Digest " + ", ".join(fields)

    @staticmethod
    def _firmware5_password(serial: str) -> str:
        """Calculate the Envoy firmware 5 installer password."""
        user, realm = b"installer", b"enphaseenergy.com"
        digest = hashlib.md5(
            b"[e]" + user + b"@" + realm + b"#" + serial.encode() + b" EnPhAsE eNeRgY "
        ).hexdigest()
        zero_count, one_count, password = digest.count("0"), digest.count("1"), ""
        for char in digest[::-1][:8]:
            if zero_count in (3, 6, 9):
                zero_count -= 1
            zero_count = min(max(zero_count, 0), 20)
            if one_count in (9, 15):
                one_count -= 1
            one_count = min(max(one_count, 0), 26)
            if char == "0":
                password += chr(ord("f") + zero_count)
                zero_count -= 1
            elif char == "1":
                password += chr(ord("@") + one_count)
                one_count -= 1
            else:
                password += char
        return password

    async def _async_digest_stream(self) -> dict[str, Any]:
        """Read one JSON event from the firmware 5 meter stream."""
        password = self._firmware5_password(self.info["serial"])
        url = f"{self.base_url}/stream/meter"
        timeout = aiohttp.ClientTimeout(total=20, sock_read=15)
        response = await self.session.get(url, timeout=timeout, ssl=self._ssl_argument())
        try:
            if response.status == 401:
                challenge = response.headers.get("WWW-Authenticate", "")
                response.release()
                authorization = self._digest_header(
                    "GET", urlsplit(url).path, challenge, "installer", password
                )
                response = await self.session.get(
                    url, headers={"Authorization": authorization},
                    timeout=timeout, ssl=self._ssl_argument(),
                )
            if response.status != 200:
                raise EnvoyAuthenticationError(f"Firmware 5 stream returned HTTP {response.status}")
            async for line in response.content:
                line = line.strip()
                if line.startswith(b"data: "):
                    try:
                        value = json.loads(line[6:])
                    except (json.JSONDecodeError, UnicodeDecodeError) as err:
                        raise EnvoyApiError("Firmware 5 returned invalid stream JSON") from err
                    if isinstance(value, dict):
                        return value
            raise EnvoyApiError("Firmware 5 meter stream closed without telemetry")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise EnvoyApiError(f"Firmware 5 stream failed: {err}") from err
        finally:
            response.release()

    async def _async_get_json(self, path: str) -> Any:
        """Read a bearer-authenticated local JSON endpoint."""
        await self.async_authenticate()
        url = f"{self.base_url}{path}"
        for attempt in range(2):
            async with self.session.get(
                url, headers={"Authorization": f"Bearer {self.token}"},
                timeout=aiohttp.ClientTimeout(total=15), ssl=self._ssl_argument(),
            ) as response:
                if response.status == 401 and attempt == 0:
                    await self.async_generate_token()
                    continue
                if response.status == 401:
                    raise EnvoyAuthenticationError("Envoy rejected the refreshed token")
                if response.status != 200:
                    raise EnvoyApiError(f"Envoy endpoint {path} returned HTTP {response.status}")
                try:
                    return await response.json(content_type=None)
                except (aiohttp.ContentTypeError, json.JSONDecodeError) as err:
                    raise EnvoyApiError(f"Envoy endpoint {path} returned invalid JSON") from err
        raise EnvoyAuthenticationError("Unable to authenticate with Envoy")

    async def async_get_data(self) -> dict[str, Any]:
        """Fetch telemetry for the detected firmware."""
        try:
            if self.info["firmware"] == 5:
                return await self._async_digest_stream()
            if self.battery_installed:
                status = await self._async_get_json("/ivp/livedata/status")
                stream_status = None
                if isinstance(status, dict):
                    stream_status = status.get("connection", {}).get("sc_stream")
                if stream_status == "disabled":
                    async with self.session.post(
                        f"{self.base_url}/ivp/livedata/stream",
                        json={"enable": 1},
                        headers={"Authorization": f"Bearer {self.token}"},
                        timeout=aiohttp.ClientTimeout(total=10),
                        ssl=self._ssl_argument(),
                    ) as response:
                        if response.status not in (200, 204):
                            message = (
                                "Unable to enable live data stream: "
                                f"HTTP {response.status}"
                            )
                            raise EnvoyApiError(message)
                return status
            return await self._async_get_json("/ivp/meters/readings")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise EnvoyApiError(f"Envoy communication failed: {err}") from err
