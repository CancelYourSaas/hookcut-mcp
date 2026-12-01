import time

import pytest
from conftest import make_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hookcut import licence, server
from hookcut.server import Clip

BASE = dict(start=0, end=5, title="t")
MSG = "is part of All-Access. Get a key at https://cancelyoursaas.com/#pricing, then run: uvx hookcut-mcp login <key> (or set CANCELYOURSAAS_KEY)."


def test_valid_plans_and_no_expiry():
    assert licence.verify(make_key())["plan"] == "all-access"
    assert licence.verify(make_key("founding"))["plan"] == "founding"
    assert licence.verify(make_key(exp=int(time.time()) + 100))["exp"]


def test_expired_badsig_wrongplan_garbage():
    for k in (make_key(exp=int(time.time()) - 5), make_key(priv=Ed25519PrivateKey.generate()),
              make_key("pro"), "nope", "CYS1.a.b", "", None):
        with pytest.raises(ValueError):
            licence.verify(k)
    good = make_key()
    h, p, s = good.split(".")
    with pytest.raises(ValueError):
        licence.verify(f"{h}.{p[:-2]}xx.{s}")


def test_missing_key_is_free(no_key):
    assert licence.current() is None
    assert licence.status().startswith("Free plan")


def test_file_source_and_login(no_key, tmp_path):
    k = make_key()
    licence.login(k)
    f = licence.key_file()
    assert oct(f.stat().st_mode & 0o777) == "0o600" and licence.current()
    assert k not in licence.status()
    with pytest.raises(ValueError):
        licence.login("CYS1.bad.bad")


def test_main_login_and_licence(no_key, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["hookcut-mcp", "licence"])
    server.main()
    assert "Free plan" in capsys.readouterr().out
    k = make_key()
    monkeypatch.setattr("sys.argv", ["hookcut-mcp", "login", k])
    server.main()
    out = capsys.readouterr().out
    assert "All-Access active" in out and k not in out
    monkeypatch.setattr("sys.argv", ["hookcut-mcp", "login", "junk"])
    with pytest.raises(SystemExit):
        server.main()


FREE = [dict(), dict(effects=["cinematic", "punch_in", "word_pop"]), dict(sfx=True)]


@pytest.mark.parametrize("kw", FREE)
def test_free_paths_unaffected(no_key, kw):
    Clip(**BASE, **kw)


PRO = [(dict(motion=["headline"]), "Clip.motion"), (dict(hf_captions="x"), "Clip.hf_captions"),
       *[(dict(effects=[e]), f"effect {e!r}") for e in __import__("hookcut").effects.CUTOUT]]


@pytest.mark.parametrize("kw,feature", PRO)
def test_pro_clip_features_gated(monkeypatch, kw, feature):
    monkeypatch.delenv(licence.ENV)
    with pytest.raises(ValueError, match=feature + " " + MSG.replace("(", r"\(").replace(")", r"\)").replace("?", r"\?").replace(".", r"\.")):
        Clip(**BASE, **kw)
    monkeypatch.setenv(licence.ENV, make_key())
    Clip(**BASE, **kw)


def test_brand_gated(no_key):
    with pytest.raises(Exception, match="brand kits is part of All-Access"):
        server.save_brand("x", accent="#FF0000")
    import asyncio
    with pytest.raises(Exception, match="brand kits is part of All-Access"):
        asyncio.run(server.render_clips("vid", [Clip(**BASE)], brand="x"))


def test_brand_accepted_with_key(monkeypatch, tmp_path):
    monkeypatch.setattr("hookcut.media.HOME", tmp_path)
    assert "Saved brand kit" in server.save_brand("x", accent="#FF0000")
