"""인증 기반 함수. 여기가 깨지면 로그인 전체가 깨진다."""
import pytest

from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    decode_access_token,
)


class TestPassword:
    def test_해시는_원문을_담지_않는다(self):
        h = get_password_hash("pw1234")
        assert "pw1234" not in h

    def test_같은_비밀번호도_매번_다른_해시(self):
        assert get_password_hash("pw1234") != get_password_hash("pw1234")

    def test_검증(self):
        h = get_password_hash("pw1234")
        assert verify_password("pw1234", h) is True
        assert verify_password("pw12345", h) is False
        assert verify_password("", h) is False


class TestToken:
    def test_발급한_토큰을_해석할_수_있다(self):
        payload = decode_access_token(create_access_token({"sub": "alice", "role": "admin"}))
        assert payload["sub"] == "alice"
        assert payload["role"] == "admin"
        assert "exp" in payload

    @pytest.mark.parametrize("bad", [
        "not.a.token",
        "",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhbGljZSJ9.wrongsignature",
    ])
    def test_잘못된_토큰은_None(self, bad):
        assert decode_access_token(bad) is None

    def test_서명이_바뀌면_거부한다(self):
        token = create_access_token({"sub": "alice"})
        head, body, sig = token.split(".")
        tampered = f"{head}.{body}.{sig[:-2]}xx"
        assert decode_access_token(tampered) is None


class TestTokenAttackVectors:
    """python-jose → PyJWT 교체(2026-12) 후에도 막아야 하는 위조 시나리오."""

    def test_alg_none_토큰_거부(self):
        # 서명 없는 'alg: none' 토큰은 받아들이면 안 된다.
        import base64, json

        def b64(d):
            return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

        none_tok = b64({"alg": "none", "typ": "JWT"}) + "." + b64({"sub": "admin"}) + "."
        assert decode_access_token(none_tok) is None

    def test_다른_시크릿으로_서명한_토큰_거부(self):
        import jwt

        forged = jwt.encode({"sub": "admin"}, "attacker-key-xxxxxxxxxxxxxxxxxx", algorithm="HS256")
        assert decode_access_token(forged) is None

    def test_다른_알고리즘_토큰_거부(self):
        # HS384 로 서명해도 HS256 만 허용하므로 거부돼야 한다(알고리즘 혼동 방지).
        import jwt
        from app.config import settings

        other = jwt.encode({"sub": "admin"}, settings.SECRET_KEY, algorithm="HS384")
        assert decode_access_token(other) is None

    def test_만료_토큰_거부(self):
        from datetime import timedelta

        expired = create_access_token({"sub": "x"}, expires_delta=timedelta(seconds=-10))
        assert decode_access_token(expired) is None


class TestSecretKeyHardening:
    """공개 기본 SECRET_KEY 로 운영되면 누구나 관리자 JWT 를 위조할 수 있다."""

    def test_공개_기본값은_실제_서명키로_쓰이지_않는다(self):
        from app.config import settings

        assert settings.SECRET_KEY != "your-secret-key-change-this-in-production"
        assert len(settings.SECRET_KEY) >= 32

    def test_빈값이면_강력한_키로_대체된다(self, tmp_path):
        from app.config import Settings

        s = Settings(SECRET_KEY="", DATA_DIR=str(tmp_path))
        assert len(s.SECRET_KEY) >= 32
        assert (tmp_path / ".secret_key").exists()

    def test_자동생성_키는_재시작에_걸쳐_유지된다(self, tmp_path):
        from app.config import Settings

        first = Settings(SECRET_KEY="", DATA_DIR=str(tmp_path)).SECRET_KEY
        second = Settings(SECRET_KEY="", DATA_DIR=str(tmp_path)).SECRET_KEY
        assert first == second
