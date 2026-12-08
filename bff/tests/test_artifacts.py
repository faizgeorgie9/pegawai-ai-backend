"""Tests for R1 Non-Text Run Artifacts: magic-byte inspection, profile confinement, engine.finalize stripping/saving,
authenticated owner-only & HTTP Range streaming, 24h public tokens, and Telegram media dispatch.
"""
import asyncio
import io
import os
import struct
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from bff import artifacts, auth, config, db, engine, hermes, telegram
from bff.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


# ---------- minimal valid binary fixtures ----------

def _make_png(width: int = 64, height: int = 32) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00"


def _make_jpeg(width: int = 120, height: int = 80) -> bytes:
    # SOI + APP0 + SOF0 + EOI
    sof0_body = struct.pack(">BHHB", 8, height, width, 3) + b"\x01\x11\x00" * 3
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_body) + 2) + sof0_body
    return b"\xff\xd8\xff\xe0\x00\x04\x00\x00" + sof0 + b"\xff\xd9"


def _make_gif(width: int = 16, height: int = 24) -> bytes:
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00;"


def _make_webp_vp8x(width: int = 320, height: int = 240) -> bytes:
    w_bytes = (width - 1).to_bytes(3, "little")
    h_bytes = (height - 1).to_bytes(3, "little")
    payload = b"\x00\x00\x00\x00" + w_bytes + h_bytes
    chunk = b"VP8X" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def _make_mp4(duration_ms: int = 2500) -> bytes:
    # ftyp box + moov/mvhd box with timescale=1000, duration=duration_ms
    ftyp = struct.pack(">I", 20) + b"ftypisom\x00\x00\x02\x00isom"
    mvhd_body = struct.pack(">B3sIIII", 0, b"\x00\x00\x00", 0, 0, 1000, duration_ms) + b"\x00" * 80
    mvhd = struct.pack(">I", 8 + len(mvhd_body)) + b"mvhd" + mvhd_body
    moov = struct.pack(">I", 8 + len(mvhd)) + b"moov" + mvhd
    return ftyp + moov


def _make_wav(duration_ms: int = 1000) -> bytes:
    byte_rate = 16000
    data_size = int(byte_rate * duration_ms / 1000)
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, byte_rate, 2, 16)
    data = b"data" + struct.pack("<I", data_size) + (b"\x00" * data_size)
    return b"RIFF" + struct.pack("<I", 4 + len(fmt) + len(data)) + b"WAVE" + fmt + data


def _make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for k, v in entries.items():
            zf.writestr(k, v)
    return buf.getvalue()


@pytest.fixture
def art_env(tmp_path, monkeypatch):
    hermes_home = tmp_path / "hermes"
    for slug in ("vina", "bram"):
        (hermes_home / "profiles" / slug / "cache" / "generated").mkdir(parents=True, exist_ok=True)
        (hermes_home / "profiles" / slug / ".env").write_text("API_SERVER_KEY=test-key\n", encoding="utf-8")

    artifact_dir = tmp_path / "bff_artifacts"
    artifact_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(config, "HERMES_HOME", hermes_home)
    monkeypatch.setattr(config, "BFF_ARTIFACT_DIR", artifact_dir)
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "https://pegawai.example.com")

    state = {
        "users": {
            "user_a": {"id": "user_a", "email": "a@colorbox.co.id", "role": "owner", "name": "Owner A", "is_active": True, "token_version": 0},
            "user_b": {"id": "user_b", "email": "b@other.co.id", "role": "owner", "name": "Owner B", "is_active": True, "token_version": 0},
        },
        "runs": {},
        "run_events": [],
        "artifacts": {},
    }

    async def fake_load_user(payload):
        uid = payload.get("sub")
        u = state["users"].get(uid)
        if not u:
            raise auth.ApiError(401, "Akun Anda tidak ditemukan.")
        return dict(u)

    monkeypatch.setattr(auth, "load_user_for_token", fake_load_user)

    async def fake_q1(sql, *params):
        s = " ".join(sql.lower().split())
        if "insert into artifacts" in s:
            aid, user_id, bot_id, run_id, session_id, name, mime, byte_count, digest, width, height, duration_ms, storage_path = params
            row = {
                "id": aid, "user_id": user_id, "bot_id": bot_id, "run_id": run_id, "session_id": session_id,
                "name": name, "mime": mime, "bytes": byte_count, "sha256": digest,
                "width": width, "height": height, "duration_ms": duration_ms,
                "storage_path": storage_path, "public_token": None, "public_expires_at": None,
                "created_at": datetime.now(timezone.utc),
            }
            state["artifacts"][aid] = row
            return dict(row)
        if "from artifacts where id = %s and user_id = %s" in s:
            aid, uid = params[0], params[1]
            r = state["artifacts"].get(aid)
            return dict(r) if r and r["user_id"] == uid else None
        if "update artifacts set public_token" in s:
            token, ttl_hours, aid, uid = params
            r = state["artifacts"].get(aid)
            if not r or r["user_id"] != uid:
                return None
            r["public_token"] = token
            r["public_expires_at"] = datetime.now(timezone.utc) + timedelta(hours=int(ttl_hours))
            return {"id": r["id"], "public_token": r["public_token"], "public_expires_at": r["public_expires_at"]}
        if "from artifacts where public_token = %s" in s:
            tok = params[0]
            now = datetime.now(timezone.utc)
            for r in state["artifacts"].values():
                if r.get("public_token") == tok and r.get("public_expires_at") and r["public_expires_at"] > now:
                    return dict(r)
            return None
        if "storage_path" in s and "from artifacts where id = %s" in s:
            r = state["artifacts"].get(params[0])
            return dict(r) if r else None
        if "from runs where id = %s and user_id = %s" in s:
            rid, uid = params[0], params[1]
            r = state["runs"].get(str(rid))
            return dict(r) if r and r["user_id"] == uid else None
        if "select user_id from runs where id = %s" in s:
            r = state["runs"].get(str(params[0]))
            return {"user_id": r["user_id"]} if r else None
        if "update runs set status =" in s:
            status, output, reasoning, error, inp, outp, total, cache, last_seq, patch, rid = params
            r = state["runs"].setdefault(str(rid), {
                "id": str(rid), "user_id": "user_a", "bot_id": "vina", "session_id": "s1",
                "group_id": None, "kind": "chat", "input": "", "meta": {}, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
            })
            meta = dict(r.get("meta") or {})
            patch_dict = getattr(patch, "obj", patch) if not isinstance(patch, dict) else patch
            meta.update(patch_dict or {})
            r.update({
                "status": status, "output": output, "reasoning": reasoning, "error": error,
                "input_tokens": inp, "output_tokens": outp, "total_tokens": total,
                "cache_read_tokens": cache, "last_seq": last_seq, "meta": meta,
            })
            return {"meta": meta}
        if "select * from runs where id = %s" in s:
            r = state["runs"].get(str(params[0]))
            return dict(r) if r else None
        return None

    async def fake_q(sql, *params):
        s = " ".join(sql.lower().split())
        if "from artifacts" in s and "where run_id = %s and user_id = %s" in s:
            rid, uid = params[0], params[1]
            rows = [dict(r) for r in state["artifacts"].values() if r.get("run_id") == str(rid) and r["user_id"] == uid]
            rows.sort(key=lambda r: (r["created_at"], r["id"]))
            return rows
        if "from artifacts" in s and "where user_id = %s" in s:
            uid, bot_id, _, session_id, _ = params
            rows = [
                dict(r) for r in state["artifacts"].values()
                if r["user_id"] == uid
                and (bot_id is None or r["bot_id"] == bot_id)
                and (session_id is None or r["session_id"] == session_id)
            ]
            rows.sort(key=lambda r: (r["created_at"], r["id"]), reverse=True)
            return rows
        if "from run_events" in s:
            return [e for e in state["run_events"] if e["run_id"] == str(params[0])]
        return []

    async def fake_ex(sql, *params):
        return None

    monkeypatch.setattr(db, "q1", fake_q1)
    monkeypatch.setattr(db, "q", fake_q)
    monkeypatch.setattr(db, "ex", fake_ex)

    return SimpleNamespace(
        hermes_home=hermes_home,
        artifact_dir=artifact_dir,
        state=state,
        token_a=auth.create_token("user_a", "a@colorbox.co.id"),
        token_b=auth.create_token("user_b", "b@other.co.id"),
    )


# ---------- 1. Magic-byte inspection & spoof detection ----------

def test_inspect_file_valid_formats_and_dimensions(tmp_path):
    png = tmp_path / "poster.png"
    png.write_bytes(_make_png(1080, 1350))
    m_png = artifacts.inspect_file(png)
    assert m_png and m_png["mime"] == "image/png" and m_png["width"] == 1080 and m_png["height"] == 1350

    jpg = tmp_path / "photo.jpg"
    jpg.write_bytes(_make_jpeg(640, 480))
    m_jpg = artifacts.inspect_file(jpg)
    assert m_jpg and m_jpg["mime"] == "image/jpeg" and m_jpg["width"] == 640 and m_jpg["height"] == 480

    gif = tmp_path / "anim.gif"
    gif.write_bytes(_make_gif(32, 48))
    m_gif = artifacts.inspect_file(gif)
    assert m_gif and m_gif["mime"] == "image/gif" and m_gif["width"] == 32 and m_gif["height"] == 48

    webp = tmp_path / "banner.webp"
    webp.write_bytes(_make_webp_vp8x(400, 200))
    m_webp = artifacts.inspect_file(webp)
    assert m_webp and m_webp["mime"] == "image/webp" and m_webp["width"] == 400 and m_webp["height"] == 200

    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(_make_mp4(3200))
    m_mp4 = artifacts.inspect_file(mp4)
    assert m_mp4 and m_mp4["mime"] == "video/mp4" and m_mp4["duration_ms"] == 3200

    webm = tmp_path / "clip.webm"
    webm.write_bytes(b"\x1a\x45\xdf\xa3\x42\x82\x84webm")
    assert artifacts.inspect_file(webm)["mime"] == "video/webm"

    mp3 = tmp_path / "voice.mp3"
    mp3.write_bytes(b"ID3\x03\x00\x00\x00\x00\x00\x00frame")
    assert artifacts.inspect_file(mp3)["mime"] == "audio/mpeg"

    ogg = tmp_path / "note.ogg"
    ogg.write_bytes(b"OggS\x00\x02")
    assert artifacts.inspect_file(ogg)["mime"] == "audio/ogg"

    wav = tmp_path / "clip.wav"
    wav.write_bytes(_make_wav(500))
    m_wav = artifacts.inspect_file(wav)
    assert m_wav and m_wav["mime"] == "audio/wav" and m_wav["duration_ms"] == 500

    pdf = tmp_path / "brief.pdf"
    pdf.write_bytes(b"%PDF-1.7\n%%EOF")
    assert artifacts.inspect_file(pdf)["mime"] == "application/pdf"

    docx = tmp_path / "doc.docx"
    docx.write_bytes(_make_zip({"[Content_Types].xml": b"<Types/>", "word/document.xml": b"<doc/>"}))
    assert artifacts.inspect_file(docx)["mime"].endswith("wordprocessingml.document")

    xlsx = tmp_path / "sheet.xlsx"
    xlsx.write_bytes(_make_zip({"[Content_Types].xml": b"<Types/>", "xl/workbook.xml": b"<wb/>"}))
    assert artifacts.inspect_file(xlsx)["mime"].endswith("spreadsheetml.sheet")

    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(_make_zip({"[Content_Types].xml": b"<Types/>", "ppt/presentation.xml": b"<p/>"}))
    assert artifacts.inspect_file(pptx)["mime"].endswith("presentationml.presentation")

    z = tmp_path / "bundle.zip"
    z.write_bytes(_make_zip({"readme.txt": b"hi"}))
    assert artifacts.inspect_file(z)["mime"] == "application/zip"

    md = tmp_path / "notes.md"
    md.write_text("# Halo\nIsi dokumen.", encoding="utf-8")
    assert artifacts.inspect_file(md)["mime"] == "text/markdown"


def test_inspect_file_rejects_spoofed_disallowed_and_oversized(tmp_path, monkeypatch):
    fake_png_txt = tmp_path / "spoof.png"
    fake_png_txt.write_text("ini cuma teks biasa bukan gambar", encoding="utf-8")
    assert artifacts.inspect_file(fake_png_txt) is None

    fake_png_exe = tmp_path / "malware.png"
    fake_png_exe.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00")
    assert artifacts.inspect_file(fake_png_exe) is None

    fake_txt_bin = tmp_path / "evil.txt"
    fake_txt_bin.write_bytes(b"MZ\x90\x00binary\x00payload")
    assert artifacts.inspect_file(fake_txt_bin) is None

    fake_docx_zip = tmp_path / "not_word.docx"
    fake_docx_zip.write_bytes(_make_zip({"random.txt": b"no office structure"}))
    assert artifacts.inspect_file(fake_docx_zip) is None

    svg = tmp_path / "xss.svg"
    svg.write_text("<svg onload=alert(1)/>", encoding="utf-8")
    assert artifacts.inspect_file(svg) is None

    html = tmp_path / "page.html"
    html.write_text("<script>alert(1)</script>", encoding="utf-8")
    assert artifacts.inspect_file(html) is None

    # Enforce max size cap cleanly without allocating 100 MB on disk
    big = tmp_path / "huge.png"
    big.write_bytes(_make_png(10, 10) + b"x" * 200)
    monkeypatch.setattr(artifacts, "MAX_ARTIFACT_BYTES", 100)
    assert artifacts.inspect_file(big) is None


# ---------- 2. Profile confinement & engine.finalize ----------

@pytest.mark.anyio
async def test_engine_finalize_confinement_copy_and_base64_stripping(art_env, tmp_path):
    vina_gen = art_env.hermes_home / "profiles" / "vina" / "cache" / "generated"
    bram_gen = art_env.hermes_home / "profiles" / "bram" / "cache" / "generated"
    outside_file = tmp_path / "secret.png"
    outside_file.write_bytes(_make_png(10, 10))
    bram_file = bram_gen / "other_bot.png"
    bram_file.write_bytes(_make_png(10, 10))
    dotenv_spoof = art_env.hermes_home / "profiles" / "vina" / ".env"

    valid_img = vina_gen / "campaign_poster.png"
    valid_img.write_bytes(_make_png(800, 600))
    spoof_img = vina_gen / "fake.png"
    spoof_img.write_text("not actually a png", encoding="utf-8")

    rid = str(uuid.uuid4())
    art_env.state["runs"][rid] = {
        "id": rid, "user_id": "user_a", "bot_id": "vina", "session_id": "sess-1",
        "group_id": None, "kind": "chat", "status": "running", "input": "Buatkan poster promo",
        "output": "", "meta": {}, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
    }
    lv = engine.Live(rid, "vina", "h-1", "chat", None, "sess-1", input="Buatkan poster promo", user_id="user_a")

    # Simulate tool.completed capturing valid image + attempted cross-profile & traversal paths
    await engine._handle(lv, 1, {
        "event": "tool.completed",
        "tool": "image_generate",
        "preview": f'{{"path": "{str(valid_img).replace(chr(92), "/")}"}}',
    })
    await engine._handle(lv, 2, {
        "event": "tool.completed",
        "tool": "image_generate",
        "preview": f"MEDIA:{outside_file}\nMEDIA:{bram_file}\nMEDIA:{dotenv_spoof}\nMEDIA:{spoof_img}\nMEDIA:../secret.png",
    })

    # Optional symlink escape check if OS permits symlink creation
    link_path = vina_gen / "symlink_escape.png"
    try:
        os.symlink(outside_file, link_path)
    except OSError:
        link_path = None
    if link_path is not None:
        lv.media_paths.append(str(link_path))

    # Subscribe to hub to inspect SSE "done" payload
    q = engine.hub.subscribe(rid)
    try:
        raw_output = (
            f"Poster promo siap!\n\n"
            f"![poster](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAA)\n"
            f"MEDIA:{valid_img}\n"
            f"MEDIA:{valid_img}\n"  # duplicate reference must deduplicate
        )
        await engine.finalize(lv, "completed", {"output": raw_output, "usage": {"input_tokens": 10, "output_tokens": 20}})

        events = []
        while not q.empty():
            events.append(q.get_nowait())
    finally:
        engine.hub.unsubscribe(rid, q)

    done_ev = next(d for t, d in events if t == "done")
    stored_run = art_env.state["runs"][rid]

    # 1) Base64 stripped from stored runs.output and SSE done output
    assert "data:image/png;base64" not in stored_run["output"]
    assert "data:image/png;base64" not in done_ev["output"]
    assert "Poster promo siap!" in stored_run["output"]

    # 2) Exactly ONE valid artifact saved (cross-profile, outside, symlink, dotfiles, spoof, and duplicates all rejected/deduped)
    assert len(done_ev["attachments"]) == 1
    att = done_ev["attachments"][0]
    assert att["name"] == "campaign_poster.png"
    assert att["mime"] == "image/png"
    assert att["width"] == 800 and att["height"] == 600
    assert att["url"] == f"/api/artifacts/{att['id']}"
    assert att["thumb_url"] == att["url"]

    # 3) Hermes' original cache file was COPIED, never moved/deleted!
    assert valid_img.exists()
    art_row = art_env.state["artifacts"][att["id"]]
    copied = Path(art_row["storage_path"])
    assert copied.exists() and copied.is_relative_to(art_env.artifact_dir)
    assert copied.read_bytes() == valid_img.read_bytes()
    # Public token must NOT be auto-minted for normal runs
    assert art_row["public_token"] is None


# ---------- 3. API endpoints, owner isolation, HTTP Range, public token ----------

@pytest.mark.anyio
async def test_artifact_routes_isolation_range_and_public_token(art_env):
    mp4_bytes = _make_mp4(1500)
    mp4_src = art_env.hermes_home / "profiles" / "vina" / "cache" / "generated" / "promo.mp4"
    mp4_src.write_bytes(mp4_bytes)

    rid = str(uuid.uuid4())
    art_env.state["runs"][rid] = {
        "id": rid, "user_id": "user_a", "bot_id": "vina", "session_id": "s1",
        "group_id": None, "kind": "chat", "status": "completed", "input": "video",
        "output": "Ini videonya", "reasoning": None, "error": None,
        "input_tokens": 5, "output_tokens": 5, "total_tokens": 10, "meta": {},
    }
    saved = await artifacts.save_from_run(
        user_id="user_a", bot_id="vina", run_id=rid, session_id="s1", candidate_paths=[str(mp4_src)]
    )
    assert len(saved) == 1
    aid = saved[0]["id"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated blocked
        r_unauth = await client.get(f"/api/artifacts/{aid}")
        assert r_unauth.status_code == 401

        # Cross-tenant gets 404 (no existence leak)
        r_other = await client.get(f"/api/artifacts/{aid}", headers={"Authorization": f"Bearer {art_env.token_b}"})
        assert r_other.status_code == 404

        r_other_list = await client.get("/api/artifacts", headers={"Authorization": f"Bearer {art_env.token_b}"})
        assert r_other_list.status_code == 200
        assert r_other_list.json()["items"] == []
        assert all(v == 0 for v in r_other_list.json()["counts"].values())

        # GET /api/features advertises aligned endpoints cleanly
        r_feat = await client.get("/api/features", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert r_feat.status_code == 200
        assert r_feat.json() == {
            "output": True,
            "pelanggan": True,
            "ai_accounts": True,
            "telegram": True,
            "skill_files": True,
            "social": True,
            "workspace": True,
            "contact_email": config.CONTACT_EMAIL,
            "usd_to_idr": config.USD_TO_IDR,
        }

        # Owner lists artifacts (bot_id, session_id, type filters + OutputPage contract) & GET /api/runs/{rid}
        r_list = await client.get("/api/artifacts?bot_id=vina&session_id=s1&type=video", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert r_list.status_code == 200
        body = r_list.json()
        assert len(body["items"]) == 1 and body["items"][0]["id"] == aid
        assert body["counts"]["video"] == 1 and body["next"] is None

        # Invalid type rejected cleanly
        r_bad_type = await client.get("/api/artifacts?type=bogus", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert r_bad_type.status_code == 400

        # Add 2 more artifacts to verify Output pagination (`before` cursor) & mixed type counts
        pdf_src = art_env.hermes_home / "profiles" / "vina" / "cache" / "generated" / "brief.pdf"
        pdf_src.write_bytes(b"%PDF-1.4\n%%EOF")
        csv_src = art_env.hermes_home / "profiles" / "vina" / "cache" / "generated" / "rekap.csv"
        csv_src.write_text("col1,col2\n1,2\n", encoding="utf-8")
        extra_saved = await artifacts.save_from_run(
            user_id="user_a", bot_id="vina", run_id=rid, session_id="s2", candidate_paths=[str(pdf_src), str(csv_src)]
        )
        assert len(extra_saved) == 2

        p1 = (await client.get("/api/artifacts?limit=2", headers={"Authorization": f"Bearer {art_env.token_a}"})).json()
        assert len(p1["items"]) == 2 and p1["next"] is not None
        assert p1["counts"] == {"image": 0, "video": 1, "audio": 0, "document": 1, "table": 1}
        p2 = (await client.get(f"/api/artifacts?limit=2&before={p1['next']}", headers={"Authorization": f"Bearer {art_env.token_a}"})).json()
        assert len(p2["items"]) == 1 and p2["next"] is None
        assert {x["id"] for x in p1["items"] + p2["items"]} == {aid, extra_saved[0]["id"], extra_saved[1]["id"]}

        # Short-lived HMAC stream link (/api/artifacts/{id}/link -> /api/artifacts/{id}/stream)
        r_link_other = await client.post(f"/api/artifacts/{aid}/link", headers={"Authorization": f"Bearer {art_env.token_b}"})
        assert r_link_other.status_code == 404
        r_link = await client.post(f"/api/artifacts/{aid}/link", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert r_link.status_code == 200
        stream_path = r_link.json()["url"].removeprefix("/bff")
        r_stream = await client.get(stream_path, headers={"Range": "bytes=0-3"})
        assert r_stream.status_code == 206 and r_stream.content == mp4_bytes[:4]
        r_stream_bad = await client.get(stream_path[:-4] + "0000")
        assert r_stream_bad.status_code == 404

        r_run = await client.get(f"/api/runs/{rid}", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert r_run.status_code == 200
        assert r_run.json()["attachments"][0]["id"] == aid

        # Full download + security headers
        r_full = await client.get(f"/api/artifacts/{aid}", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert r_full.status_code == 200
        assert r_full.content == mp4_bytes
        assert r_full.headers["x-content-type-options"] == "nosniff"
        assert r_full.headers["accept-ranges"] == "bytes"
        assert "inline;" in r_full.headers["content-disposition"]

        # Force attachment download
        r_dl = await client.get(f"/api/artifacts/{aid}?download=1", headers={"Authorization": f"Bearer {art_env.token_a}"})
        assert "attachment;" in r_dl.headers["content-disposition"]

        # HTTP Range partial playback (206) + 416 unsatisfiable
        r_part = await client.get(
            f"/api/artifacts/{aid}",
            headers={"Authorization": f"Bearer {art_env.token_a}", "Range": "bytes=0-7"},
        )
        assert r_part.status_code == 206
        assert r_part.content == mp4_bytes[:8]
        assert r_part.headers["content-range"] == f"bytes 0-7/{len(mp4_bytes)}"

        r_suffix = await client.get(
            f"/api/artifacts/{aid}",
            headers={"Authorization": f"Bearer {art_env.token_a}", "Range": "bytes=-6"},
        )
        assert r_suffix.status_code == 206
        assert r_suffix.content == mp4_bytes[-6:]

        r_bad_range = await client.get(
            f"/api/artifacts/{aid}",
            headers={"Authorization": f"Bearer {art_env.token_a}", "Range": f"bytes={len(mp4_bytes) + 10}-{len(mp4_bytes) + 20}"},
        )
        assert r_bad_range.status_code == 416

        # Public token ONLY works after mint_public_token & while unexpired
        r_pub_missing = await client.get("/api/public/artifacts/nonexistent-token-value-1234")
        assert r_pub_missing.status_code == 404

        minted = await artifacts.mint_public_token(aid, "user_a", ttl_hours=24)
        r_pub_ok = await client.get(f"/api/public/artifacts/{minted['token']}")
        assert r_pub_ok.status_code == 200
        assert r_pub_ok.content == mp4_bytes

        # Expired token returns 404
        art_env.state["artifacts"][aid]["public_expires_at"] = datetime.now(timezone.utc) - timedelta(minutes=1)
        r_pub_exp = await client.get(f"/api/public/artifacts/{minted['token']}")
        assert r_pub_exp.status_code == 404


# ---------- 4. Telegram media delivery ----------

@pytest.mark.anyio
async def test_telegram_delivers_media_by_type_and_oversized_fallback(art_env, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "mock_telegram_test_token")
    telegram._outbox_log.clear()
    telegram._seen_update_ids.clear()

    gen_dir = art_env.hermes_home / "profiles" / "vina" / "cache" / "generated"
    png_p = gen_dir / "design.png"
    png_p.write_bytes(_make_png(200, 200))
    mp3_p = gen_dir / "voice.mp3"
    mp3_p.write_bytes(b"ID3\x03\x00\x00\x00\x00\x00\x00audio")
    mp4_p = gen_dir / "reel.mp4"
    mp4_p.write_bytes(_make_mp4(1000))
    pdf_p = gen_dir / "brief.pdf"
    pdf_p.write_bytes(b"%PDF-1.4\n%%EOF")

    rid = str(uuid.uuid4())
    atts = await artifacts.save_from_run(
        user_id="user_a", bot_id="vina", run_id=rid, session_id="s-tg",
        candidate_paths=[str(png_p), str(mp3_p), str(mp4_p), str(pdf_p)],
    )
    assert len(atts) == 4

    vina_bot = {"id": "vina", "name": "Vina", "role": "Designer", "team": "marketing"}

    async def owner(_bot_id=None):
        return "user_a"

    async def get_bot(_uid, _bid):
        return dict(vina_bot)

    async def load_chat(_cid):
        return {"chat_id": 77701, "user_id": "user_a", "bot_id": "vina", "session_id": "s-tg"}

    async def noop(*_a, **_kw):
        return None

    async def chat_turn(*_a, **_kw):
        return {"id": rid}, []

    async def wait_done(_rid):
        return {
            "id": rid,
            "status": "completed",
            "output": f"Ini desainnya kak!\nMEDIA:{png_p}",
            "meta": {"attachments": atts},
            "error": None,
        }

    monkeypatch.setattr(telegram.auth, "service_user", owner)
    monkeypatch.setattr(telegram.bots, "get_bot", get_bot)
    monkeypatch.setattr(telegram, "_load_chat", load_chat)
    monkeypatch.setattr(telegram, "_save_chat", noop)
    monkeypatch.setattr(telegram, "send_chat_action", noop)
    monkeypatch.setattr(telegram.engine, "chat_turn", chat_turn)
    monkeypatch.setattr(telegram.engine, "wait_done", wait_done)

    res = await telegram.process_telegram_update(
        {
            "update_id": 91001,
            "message": {"message_id": 1, "chat": {"id": 77701}, "text": "Buatkan materi promosi"},
        },
        secret_token=telegram.TELEGRAM_WEBHOOK_SECRET,
    )
    assert res["ok"] is True
    assert "MEDIA:" not in res["agent_reply"]
    assert "Ini desainnya kak!" in res["agent_reply"]

    media_entries = [e for e in telegram._outbox_log if "method" in e]
    methods = [e["method"] for e in media_entries]
    assert methods == ["sendPhoto", "sendAudio", "sendVideo", "sendDocument"]

    # Oversized (> 50 MB) falls back to link message cleanly
    huge_att = {
        "id": atts[0]["id"],
        "name": "huge_video.mp4",
        "mime": "video/mp4",
        "bytes": 60 * 1024 * 1024,
    }
    res_big = await telegram.send_telegram_media(77701, huge_att, mock=True)
    assert res_big["method"] == "link_fallback"
    assert "melebihi batas ukuran Telegram" in telegram._outbox_log[-1]["text"]

    # Media-only response (empty prose after stripping MEDIA:) must still send media without unavailable fallback
    async def wait_media_only(_rid):
        return {
            "id": rid,
            "status": "completed",
            "output": f"MEDIA:{png_p}",
            "meta": {"attachments": [atts[0]]},
            "error": None,
        }

    telegram._outbox_log.clear()
    monkeypatch.setattr(telegram.engine, "wait_done", wait_media_only)
    res_only = await telegram.process_telegram_update(
        {"update_id": 91002, "message": {"message_id": 2, "chat": {"id": 77701}, "text": "Kirim gambarnya aja"}},
        secret_token=telegram.TELEGRAM_WEBHOOK_SECRET,
    )
    assert res_only["agent_reply"] == ""
    assert [e.get("method") for e in telegram._outbox_log if "method" in e] == ["sendPhoto"]
