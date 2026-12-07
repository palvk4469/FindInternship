"""The browser extension: the download on the site matches the source, and the app knows who
has set it up."""

import zipfile
from pathlib import Path

from httpx import AsyncClient

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "extension"
DOWNLOAD = ROOT / "web" / "public" / "findintern-extension.zip"


def test_download_matches_the_extension_source() -> None:
    """Run scripts/pack-extension.sh after changing anything in extension/."""
    with zipfile.ZipFile(DOWNLOAD) as z:
        packed = {
            Path(n).relative_to("findintern-extension").as_posix(): z.read(n)
            for n in z.namelist()
            if not n.endswith("/")
        }
    source = {
        p.relative_to(SOURCE).as_posix(): p.read_bytes() for p in SOURCE.rglob("*") if p.is_file()
    }
    assert packed == source


async def test_me_says_whether_the_extension_is_set_up(user_client: AsyncClient) -> None:
    assert (await user_client.get("/api/auth/me")).json()["has_extension"] is False
    token = (await user_client.post("/api/tokens", json={"name": "Browser extension"})).json()
    assert (await user_client.get("/api/auth/me")).json()["has_extension"] is True
    await user_client.delete(f"/api/tokens/{token['id']}")
    assert (await user_client.get("/api/auth/me")).json()["has_extension"] is False
