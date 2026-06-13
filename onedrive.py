"""
Microsoft Graph helper for OneDrive storage (app-only / client credentials).

Stores files under:
    OneDrive(GRAPH_DRIVE_USER) / ATS_ROOT_FOLDER / {COMPANY} / {YEAR} / file

Follows lessons learned on this account:
  * Graph writes are eventually consistent -> upload helpers retry.
  * Keep calls resilient; callers treat OneDrive sync as best-effort (fire & forget).
"""
import time
import httpx

from config import get_settings

settings = get_settings()
GRAPH = "https://graph.microsoft.com/v1.0"
TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"

_token_cache = {"value": None, "exp": 0}


def graph_configured() -> bool:
    return bool(settings.GRAPH_TENANT_ID and settings.GRAPH_CLIENT_ID and settings.GRAPH_CLIENT_SECRET)


def _get_token() -> str:
    now = time.time()
    if _token_cache["value"] and _token_cache["exp"] > now + 60:
        return _token_cache["value"]
    url = TOKEN_URL.format(tenant=settings.GRAPH_TENANT_ID)
    data = {
        "client_id": settings.GRAPH_CLIENT_ID,
        "client_secret": settings.GRAPH_CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }
    r = httpx.post(url, data=data, timeout=30)
    r.raise_for_status()
    js = r.json()
    _token_cache["value"] = js["access_token"]
    _token_cache["exp"] = now + js.get("expires_in", 3600)
    return _token_cache["value"]


def _headers():
    return {"Authorization": f"Bearer {_get_token()}"}


def _drive_root() -> str:
    return f"{GRAPH}/users/{settings.GRAPH_DRIVE_USER}/drive"


def ensure_folder(path_parts):
    """Create nested folders if missing. path_parts e.g. ['ATS','BSC','2026']."""
    parent = "root"
    built = ""
    for part in path_parts:
        built = f"{built}/{part}" if built else part
        # try to read it
        url = f"{_drive_root()}/root:/{built}"
        r = httpx.get(url, headers=_headers(), timeout=30)
        if r.status_code == 200:
            parent = "root"
            continue
        # create under parent
        create_url = f"{_drive_root()}/root:/{('/'.join(built.split('/')[:-1]))}:/children" \
            if "/" in built else f"{_drive_root()}/root/children"
        payload = {"name": part, "folder": {}, "@microsoft.graph.conflictBehavior": "rename"}
        httpx.post(create_url, headers=_headers(), json=payload, timeout=30)
    return built


def upload_bytes(folder_parts, filename: str, content: bytes, content_type="application/octet-stream"):
    """
    Upload (overwrite) a small file (<4MB) and return (web_url, drive_path).
    Retries to ride out Graph eventual-consistency / transient errors.
    """
    if not graph_configured():
        return None, None
    ensure_folder(folder_parts)
    drive_path = "/".join(folder_parts + [filename])
    url = f"{_drive_root()}/root:/{drive_path}:/content"
    last_exc = None
    for attempt in range(4):
        try:
            r = httpx.put(
                url, headers={**_headers(), "Content-Type": content_type},
                content=content, timeout=120,
            )
            if r.status_code in (200, 201):
                js = r.json()
                return js.get("webUrl"), drive_path
            last_exc = Exception(f"HTTP {r.status_code}: {r.text[:200]}")
        except Exception as e:  # noqa: BLE001
            last_exc = e
        time.sleep(1.5 * (attempt + 1))
    raise last_exc or RuntimeError("upload failed")
