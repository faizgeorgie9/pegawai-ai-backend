"""Which workspace owns the Colorbox demo material.

One business (the Colorbox example, tenant `config.COLORBOX_TENANT`) ships with a marketing knowledge bundle, a
product catalog, the CS v2.1 simulator data, five builtin employees and the WhatsApp CS replies. Every other
workspace is its own business: it starts clean and is grounded only on its own Profil Bisnis and knowledge base.
Keeping the rule here means no caller has to spell the tenant id.
"""
from . import config
from .errors import ApiError

COLORBOX_ONLY = "Bagian ini khusus contoh Colorbox dan tidak tersedia di ruang kerja Anda."


def is_colorbox(tenant_id: str | None) -> bool:
    """The tenant whose data is the Colorbox example (the workspace's tenant id, never the login account)."""
    return isinstance(tenant_id, str) and tenant_id.strip() == config.COLORBOX_TENANT


def require_colorbox(tenant_id: str | None, message: str = COLORBOX_ONLY) -> None:
    """Refuse a Colorbox-only feature for every other workspace (404: it does not exist there)."""
    if not is_colorbox(tenant_id):
        raise ApiError(404, message)
