"""match_violations_to_products 의 유사 제품 처리 테스트.

v7/v8/v9 처럼 제목이 거의 같은 버전들이 "유사하다"는 이유로 조용히 하나의 제품에
병합되던 문제를, 사용자 선택(force_new_product / target_product_id)으로 분리할 수
있게 한 동작을 검증한다.

provided_metadata 경로만 쓰므로 AI 를 호출하지 않는다. DB 는 메모리 SQLite 를 쓴다.
"""
import asyncio

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  Base.metadata 에 모든 모델 등록
from app.database import Base
from app.models.product import Product
from app.models.version import Version
from app.models.filename_violation import FilenameViolation
from app.core import auto_matcher
from app.core.auto_matcher import match_violations_to_products, derive_search_title


@pytest.fixture
def db(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # 외부 부수효과 차단 (디스코드 알림은 백그라운드 스레드를 띄운다)
    monkeypatch.setattr(auto_matcher.discord_notifier, "send_new_items_background", lambda *a, **k: None)

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


def _make_product(db, title, folder_path, release_year=None):
    p = Product(title=title, folder_path=folder_path, category="Utility", release_year=release_year)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _make_violation(db, folder_path, file_name):
    v = FilenameViolation(
        folder_path=folder_path,
        file_name=file_name,
        violation_type="scan",
        is_resolved=False,
        classification="product",
        classification_auto=True,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def _run(**kwargs):
    return asyncio.run(match_violations_to_products(**kwargs))


class TestDeriveSearchTitle:
    def test_provided_title_우선(self):
        assert derive_search_title("/lib/EDrv8", {"title": "EasyDrivers 8"}) == "EasyDrivers 8"

    def test_메타없으면_폴더명_파싱(self):
        # 폴더명을 파싱한 software_name 을 쓴다 (정확한 값보다 '비어있지 않음'이 핵심)
        assert derive_search_title("/lib/EDrv8", None)


class TestSimilarMerge:
    def test_플래그_없으면_유사제품에_병합(self, db):
        """기존 동작: 'EasyDrivers 7' 이 있으면 'EasyDrivers 8' 은 그 제품에 병합된다."""
        existing = _make_product(db, "EasyDrivers 7", "/lib/EasyDrv7", release_year=2024)
        v = _make_violation(db, "/lib/EDrv8", "EDrv8.exe")

        results = _run(
            db=db, violations=[v], ai_provider="gemini", ai_model="x", api_key="",
            skip_clarity_check=True, provided_metadata={"title": "EasyDrivers 8"},
        )

        assert results["matched"] == 1
        assert len(results["duplicates"]) == 1
        assert db.query(Product).count() == 1
        assert results["products"][0]["id"] == existing.id

    def test_force_new_product_는_새_제품_생성(self, db):
        """force_new_product=True 면 유사해도 새 제품을 만든다 (버전 분리)."""
        _make_product(db, "EasyDrivers 7", "/lib/EasyDrv7", release_year=2024)
        v = _make_violation(db, "/lib/EDrv8", "EDrv8.exe")

        results = _run(
            db=db, violations=[v], ai_provider="gemini", ai_model="x", api_key="",
            skip_clarity_check=True, provided_metadata={"title": "EasyDrivers 8"},
            force_new_product=True,
        )

        assert results["matched"] == 1
        assert len(results["duplicates"]) == 0
        assert db.query(Product).count() == 2
        new = db.query(Product).filter(Product.folder_path == "/lib/EDrv8").first()
        assert new is not None
        assert new.title == "EasyDrivers 8"

    def test_target_product_id_는_정확히_그_제품에_붙는다(self, db):
        """제목이 거의 같은 제품이 여럿이어도 id 로 지정한 제품에만 버전이 붙는다."""
        p7 = _make_product(db, "EasyDrivers 7", "/lib/EasyDrv7", release_year=2024)
        p9 = _make_product(db, "EasyDrivers 9", "/lib/EDv9", release_year=2026)
        v = _make_violation(db, "/lib/EDrv8", "EDrv8.exe")

        results = _run(
            db=db, violations=[v], ai_provider="gemini", ai_model="x", api_key="",
            skip_clarity_check=True, provided_metadata={"title": "EasyDrivers 8"},
            target_product_id=p9.id,
        )

        assert results["matched"] == 1
        assert db.query(Product).count() == 2  # 새 제품을 만들지 않음
        # 버전이 정확히 p9 에 붙었는지 (p7 아님)
        ver = db.query(Version).filter(Version.file_path == "/lib/EDrv8/EDrv8.exe").first()
        assert ver is not None
        assert ver.product_id == p9.id
        # 지정 제품의 메타데이터(title)는 덮어쓰지 않는다
        db.refresh(p9)
        assert p9.title == "EasyDrivers 9"

    def test_target_product_id_없는_id_면_실패로_기록(self, db):
        v = _make_violation(db, "/lib/EDrv8", "EDrv8.exe")
        results = _run(
            db=db, violations=[v], ai_provider="gemini", ai_model="x", api_key="",
            skip_clarity_check=True, provided_metadata={"title": "EasyDrivers 8"},
            target_product_id=99999,
        )
        assert results["matched"] == 0
        assert results["failed"] == 1
