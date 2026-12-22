"""The per-run instruction builder (decision: the BFF retrieves before the run). Every workspace is grounded on its own
Profil Bisnis here and on its own knowledge base, which engine.chat_turn appends afterwards."""
import hashlib
from pathlib import Path

from . import package_data
from .errors import ApiError

CS_INSTRUCTIONS = Path(__file__).resolve().parent.parent / "knowledge" / "customer-service.md"
INSTRUCTIONS_VERSION = "cs-3.0"  # keep in step with the version line of that file

TEAM_WORKFLOW = {"marketing": "marketing", "customer_support": "cs"}


PROFILE_NOTE = ("# PROFIL BISNIS (fakta usaha milik pengguna)\n"
                "Profil Bisnis ini adalah satu-satunya fakta usaha yang boleh dipakai: nama usaha, bidang, produk, "
                "harga, promo, kebijakan, dan kontak. Jangan mengarang yang tidak ada di sini atau di materi "
                "pengetahuan pengguna; bila perlu, tanyakan satu baris kepada pemilik usaha.")


def profile_block(values: dict | None) -> str:
    """The workspace's own business facts, one line per filled field. No profile yet says so honestly."""
    values = values or {}
    lines = [f"- {f['label']}: {values[f['key']].strip()}" for f in package_data.BUSINESS_FIELDS
             if isinstance(values.get(f["key"]), str) and values[f["key"]].strip()]
    if not lines:
        return PROFILE_NOTE + "\n- Profil Bisnis belum diisi. Tanyakan nama usaha, produk, dan gayanya dulu."
    return PROFILE_NOTE + "\n" + "\n".join(lines)


def check_workflow(team: str, workflow: str) -> None:
    if TEAM_WORKFLOW.get(team) != workflow:
        raise ApiError(400, "Workflow tidak cocok dengan tim bot ini")


def build_context(team: str, workflow: str, base: str | None, profile: dict | None) -> tuple[str, dict]:
    """(instructions, meta) for a run with `workflow`. `base` is the client's own instruction; it never replaces the
    customer-service rules."""
    check_workflow(team, workflow)
    if workflow == "cs":
        return CS_INSTRUCTIONS.read_text(encoding="utf-8").strip() + "\n\n" + profile_block(profile), {
            "workflow": workflow, "instructions_version": INSTRUCTIONS_VERSION}
    parts = [base.strip()] if base and base.strip() else []
    return "\n\n".join([*parts, profile_block(profile)]), {"workflow": workflow}


def prompt_hash(instructions: str | None, input_: str) -> str:
    return hashlib.sha256(((instructions or "") + "\n" + input_).encode("utf-8")).hexdigest()
