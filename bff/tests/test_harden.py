from ruamel.yaml import YAML

from bff import harden, hermes


def test_composite_cli_toolset_is_expanded_and_stripped(tmp_path, monkeypatch):
    """A cloned profile with `cli: [hermes-cli]` (a bundle that switches on terminal, file, ...) must end up
    with only the safe toolsets, or every new employee fails the post-create verify ("Pembatasan alat bot belum aktif")."""
    profile = tmp_path / "baru"
    profile.mkdir()
    (profile / "config.yaml").write_text(
        "platform_toolsets:\n  cli: [hermes-cli]\n  api_server: [web, clarify]\napprovals:\n  mode: manual\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(hermes, "profile_dir", lambda slug: tmp_path / slug)
    monkeypatch.setattr(harden, "cli_enabled_toolsets", lambda slug: ["web", "terminal", "file", "browser", "clarify"])
    monkeypatch.setattr(harden.bridge, "_toolset_for", lambda data: False)
    monkeypatch.setattr(harden, "ensure_telegram_start_hook", lambda slug: False)

    assert harden.harden("baru") is True
    cfg = YAML().load((profile / "config.yaml").read_text(encoding="utf-8"))
    assert list(cfg["platform_toolsets"]["cli"]) == ["web", "clarify"]
    assert cfg["tts"]["provider"] == "edge"


def test_hermes_default_phone_and_chat_plugins_are_disabled(tmp_path, monkeypatch):
    """Hermes 1.0 enables hermes-mobile-app-connector (contacts, location, health tools) in every profile on first
    start; an employee must never get those, so harden moves it (and the unused QQ/WeChat platforms) to disabled."""
    profile = tmp_path / "rian"
    profile.mkdir()
    (profile / "config.yaml").write_text(
        "platform_toolsets:\n  cli: [web]\n  api_server: [web, clarify]\napprovals:\n  mode: manual\ntts:\n  provider: edge\n"
        "plugins:\n  enabled: [google, hermes-mobile-app-connector, qqbot, weixin]\n  disabled: []\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(hermes, "profile_dir", lambda slug: tmp_path / slug)
    monkeypatch.setattr(harden.bridge, "_toolset_for", lambda data: False)
    monkeypatch.setattr(harden, "ensure_telegram_start_hook", lambda slug: False)

    assert harden.harden("rian") is True
    cfg = YAML().load((profile / "config.yaml").read_text(encoding="utf-8"))
    assert list(cfg["plugins"]["enabled"]) == ["google"]
    assert list(cfg["plugins"]["disabled"]) == ["hermes-mobile-app-connector", "qqbot", "weixin"]
    assert harden.harden("rian") is False  # idempotent
