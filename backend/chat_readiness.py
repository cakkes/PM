import asyncio
import socket
from dataclasses import dataclass, asdict, field

import httpx


OPENROUTER_HOST = "openrouter.ai"
OPENROUTER_PING_URL = "https://openrouter.ai/api/v1/models"
ANTHROPIC_HOST = "api.anthropic.com"
ANTHROPIC_PING_URL = "https://api.anthropic.com/v1/models"

DNS_FALLBACK_METHODS = [
    "System DNS resolution",
    "Cloudflare DNS-over-HTTPS (1.1.1.1)",
    "Google DNS-over-HTTPS (dns.google)",
]


@dataclass
class ReadinessCheck:
    name: str
    ok: bool
    detail: str
    resolved_ips: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ChatReadiness:
    chat_ready: bool
    status: str
    checks: list[ReadinessCheck]
    alternative_methods: list[str]

    def to_dict(self) -> dict:
        return {
            "chat_ready": self.chat_ready,
            "status": self.status,
            "checks": [check.to_dict() for check in self.checks],
            "alternative_methods": self.alternative_methods,
        }

    def error_detail(self) -> str:
        if self.chat_ready:
            return "chat ready"
        checks_by_name = {check.name: check for check in self.checks}

        openrouter_key = checks_by_name.get("openrouter_key")
        anthropic_key = checks_by_name.get("anthropic_key")
        if (openrouter_key and not openrouter_key.ok) and (anthropic_key and not anthropic_key.ok):
            return "chat not ready: OPENROUTER_API_KEY and ANTHROPIC_API_KEY are missing."

        system_dns = checks_by_name.get("system_dns")
        doh_cloudflare = checks_by_name.get("doh_cloudflare")
        doh_google = checks_by_name.get("doh_google")
        if (
            system_dns
            and doh_cloudflare
            and doh_google
            and (not system_dns.ok and not doh_cloudflare.ok and not doh_google.ok)
        ):
            return (
                "chat not ready: DNS resolution failed for all configured methods "
                "(system, Cloudflare DoH, Google DoH)."
            )

        openrouter_reachability = checks_by_name.get("openrouter_reachability")
        anthropic_reachability = checks_by_name.get("anthropic_reachability")
        if (
            openrouter_reachability
            and anthropic_reachability
            and (not openrouter_reachability.ok and not anthropic_reachability.ok)
        ):
            return (
                "chat not ready: both OpenRouter and Anthropic are unreachable with current configuration."
            )

        failed_checks = [check for check in self.checks if not check.ok]
        if not failed_checks:
            return "chat not ready"
        first = failed_checks[0]
        return f"chat not ready: {first.name} failed ({first.detail})"


class ChatReadinessChecker:
    def __init__(
        self,
        *,
        openrouter_api_key: str,
        anthropic_api_key: str,
        host: str = OPENROUTER_HOST,
        timeout_seconds: float = 5.0,
        openrouter_ping_url: str = OPENROUTER_PING_URL,
        anthropic_ping_url: str = ANTHROPIC_PING_URL,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._openrouter_api_key = openrouter_api_key
        self._anthropic_api_key = anthropic_api_key
        self._host = host
        self._timeout_seconds = timeout_seconds
        self._openrouter_ping_url = openrouter_ping_url
        self._anthropic_ping_url = anthropic_ping_url
        self._transport = transport

    async def check(self) -> ChatReadiness:
        checks: list[ReadinessCheck] = []
        openrouter_key = self._check_provider_key(
            check_name="openrouter_key",
            env_name="OPENROUTER_API_KEY",
            api_key=self._openrouter_api_key,
        )
        anthropic_key = self._check_provider_key(
            check_name="anthropic_key",
            env_name="ANTHROPIC_API_KEY",
            api_key=self._anthropic_api_key,
        )
        checks.extend([openrouter_key, anthropic_key])

        system_dns = await self._check_system_dns()
        checks.append(system_dns)

        # Run DoH checks regardless so we always report fallback status.
        doh_checks = await self._check_dns_over_https()
        checks.extend(doh_checks)

        openrouter_reachability, anthropic_reachability = await asyncio.gather(
            self._check_openrouter_reachability(),
            self._check_anthropic_reachability(),
        )
        checks.extend([openrouter_reachability, anthropic_reachability])

        dns_ready = system_dns.ok or any(check.ok for check in doh_checks)
        credentials_ready = openrouter_key.ok or anthropic_key.ok
        provider_ready = openrouter_reachability.ok or anthropic_reachability.ok
        chat_ready = dns_ready and credentials_ready and provider_ready
        status = "chat ready" if chat_ready else "chat not ready"
        return ChatReadiness(
            chat_ready=chat_ready,
            status=status,
            checks=checks,
            alternative_methods=DNS_FALLBACK_METHODS,
        )

    def _check_provider_key(self, *, check_name: str, env_name: str, api_key: str) -> ReadinessCheck:
        if api_key:
            return ReadinessCheck(name=check_name, ok=True, detail=f"{env_name} is set.")
        return ReadinessCheck(
            name=check_name,
            ok=False,
            detail=f"{env_name} is missing.",
        )

    async def _check_system_dns(self) -> ReadinessCheck:
        loop = asyncio.get_running_loop()
        try:
            infos = await loop.run_in_executor(
                None,
                lambda: socket.getaddrinfo(self._host, 443, type=socket.SOCK_STREAM),
            )
            addresses = sorted({item[4][0] for item in infos if item and item[4]})
            if not addresses:
                return ReadinessCheck(
                    name="system_dns",
                    ok=False,
                    detail=f"No addresses returned for {self._host}.",
                )
            return ReadinessCheck(
                name="system_dns",
                ok=True,
                detail=f"Resolved {self._host} via system DNS.",
                resolved_ips=addresses,
            )
        except OSError as exc:
            return ReadinessCheck(
                name="system_dns",
                ok=False,
                detail=str(exc),
            )

    async def _check_dns_over_https(self) -> list[ReadinessCheck]:
        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
            cloudflare = await self._run_doh_check(
                client=client,
                name="doh_cloudflare",
                url=f"https://1.1.1.1/dns-query?name={self._host}&type=A",
                headers={"accept": "application/dns-json"},
            )
            google = await self._run_doh_check(
                client=client,
                name="doh_google",
                url=f"https://dns.google/resolve?name={self._host}&type=A",
                headers={},
            )
        return [cloudflare, google]

    async def _run_doh_check(
        self,
        *,
        client: httpx.AsyncClient,
        name: str,
        url: str,
        headers: dict,
    ) -> ReadinessCheck:
        try:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            payload = response.json()
            status = payload.get("Status")
            answers = payload.get("Answer", [])
            addresses = [
                item.get("data")
                for item in answers
                if isinstance(item, dict)
                and isinstance(item.get("data"), str)
                and "." in item.get("data")
            ]
            if status != 0 or not addresses:
                return ReadinessCheck(
                    name=name,
                    ok=False,
                    detail=f"DoH query returned status={status}.",
                )
            return ReadinessCheck(
                name=name,
                ok=True,
                detail=f"Resolved {self._host} via {name}.",
                resolved_ips=sorted(set(addresses)),
            )
        except Exception as exc:
            return ReadinessCheck(
                name=name,
                ok=False,
                detail=str(exc),
            )

    async def _check_openrouter_reachability(self) -> ReadinessCheck:
        if not self._openrouter_api_key:
            return ReadinessCheck(
                name="openrouter_reachability",
                ok=False,
                detail="OPENROUTER_API_KEY not configured.",
            )
        headers = {"Authorization": f"Bearer {self._openrouter_api_key}"}
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(self._openrouter_ping_url, headers=headers)
            if response.status_code == 200:
                return ReadinessCheck(
                    name="openrouter_reachability",
                    ok=True,
                    detail=f"OpenRouter reachable (status {response.status_code}).",
                )
            return ReadinessCheck(
                name="openrouter_reachability",
                ok=False,
                detail=f"Unexpected status {response.status_code} from OpenRouter.",
            )
        except Exception as exc:
            return ReadinessCheck(
                name="openrouter_reachability",
                ok=False,
                detail=str(exc),
            )

    async def _check_anthropic_reachability(self) -> ReadinessCheck:
        if not self._anthropic_api_key:
            return ReadinessCheck(
                name="anthropic_reachability",
                ok=False,
                detail="ANTHROPIC_API_KEY not configured.",
            )
        headers = {
            "x-api-key": self._anthropic_api_key,
            "anthropic-version": "2023-06-01",
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(self._anthropic_ping_url, headers=headers)
            if response.status_code == 200:
                return ReadinessCheck(
                    name="anthropic_reachability",
                    ok=True,
                    detail="Anthropic reachable (status 200).",
                )
            return ReadinessCheck(
                name="anthropic_reachability",
                ok=False,
                detail=f"Unexpected status {response.status_code} from Anthropic.",
            )
        except Exception as exc:
            return ReadinessCheck(
                name="anthropic_reachability",
                ok=False,
                detail=str(exc),
            )
