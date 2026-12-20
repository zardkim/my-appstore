"""
통합 AI 자동 매칭 로직
모든 매칭 작업에서 동일한 로직을 사용하도록 통합
"""
import os
import re
import asyncio
import logging
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from difflib import SequenceMatcher

from app.models.filename_violation import FilenameViolation
from app.models.product import Product
from app.models.version import Version
from app.core.ai_metadata import AIMetadataGeneratorV2 as AIMetadataGenerator
from app.core.parser import FilenameParser
from app.core.redis_cache import invalidate_cache
from app.core import discord_notifier

logger = logging.getLogger(__name__)

# API 오류로 매칭을 중단해야 하는 에러 타입
FATAL_API_ERRORS = {'rate_limit', 'insufficient_quota', 'invalid_api_key', 'api_key_blocked'}


def extract_version_from_title(title: str) -> Optional[str]:
    """
    제목에서 버전/연도 정보 추출 (유사도 비교 시 버전 구분용)

    Args:
        title: 제품 타이틀

    Returns:
        버전/연도 문자열 또는 None
    """
    if not title:
        return None

    # 연도 패턴 (2003, 2007, 2010, 2019, 2024 등)
    # \b는 '_'를 단어 문자로 취급하므로 'v2026', '_2024_'처럼 연도가 영문자/
    # 언더스코어에 바로 붙어있으면 매치되지 않는다. 숫자가 아닌 경계를 직접 확인.
    year_match = re.search(r'(?<!\d)((?:19|20)\d{2})(?!\d)', title)
    if year_match:
        return year_match.group(1)

    # 특수 버전 (365, 360 등)
    special_match = re.search(r'\b(365|360)\b', title)
    if special_match:
        return special_match.group(1)

    # 주요 버전 번호 (v10, v11, 단독 숫자 제외)
    ver_match = re.search(r'\bv?(\d+(?:\.\d+)+)\b', title)
    if ver_match:
        return ver_match.group(1)

    return None


_YEAR_ONLY_PATTERN = re.compile(r'^(?:19|20)\d{2}$')


def _is_year_signature(value: Optional[str]) -> bool:
    """시그니처 문자열이 순수 연도(예: "2026")인지 확인.

    release_year 컬럼은 항상 연도만 저장하지만, extract_version_from_title은
    제목에 따라 연도("2026") 또는 점버전("25.0")을 반환할 수 있다. 둘의 "종류"가
    다르면 값이 달라도 서로 다른 제품이라는 증거가 아니므로 구분해서 취급해야 한다
    (예: 후보 제목 "Photoshop v25.0" vs 기존 제품 release_year=2024인 "Photoshop 2024").
    """
    return bool(value) and bool(_YEAR_ONLY_PATTERN.match(value))


def get_product_version_signature(product: Product) -> Optional[str]:
    """
    제품의 버전/연도 시그니처를 추출 (title 우선, 실패 시 folder_path로 폴백)

    AI가 title을 생성할 때 "공식 제품명"만 요구받으므로 연도를 생략하는 경우가
    있음 (예: "AutoCAD 2026" 폴더 → title "AutoCAD"). 이 경우 title만으로는
    버전을 구분할 수 없으므로, AI가 손대지 않은 원본 폴더명에서 다시 추출을
    시도해 "AutoCAD 2026"과 "AutoCAD 2027"이 같은 제품으로 오인되지 않도록 함

    release_year 컬럼이 채워져 있으면(파서가 생성 시점에 직접 계산한 값이라
    title/folder_path 문자열 재파싱보다 신뢰도가 높음) 이를 최우선으로 사용하고,
    NULL인 레거시 행에 대해서만 기존 title→folder_path 정규식 폴백을 유지한다.
    """
    if product.release_year:
        return str(product.release_year)

    version = extract_version_from_title(product.title)
    if version:
        return version

    if product.folder_path:
        folder_name = os.path.basename(product.folder_path.rstrip('/\\'))
        version = extract_version_from_title(folder_name)
        if version:
            return version

    return None


def normalize_title(title: str) -> str:
    """
    제품 타이틀을 정규화하여 비교 가능하도록 만듦

    Args:
        title: 원본 타이틀

    Returns:
        정규화된 타이틀 (소문자, 불필요한 공백/특수문자 제거)
    """
    if not title:
        return ""

    # 소문자 변환
    normalized = title.lower()

    # 특수문자 제거 (단어 구분을 위한 공백은 유지)
    normalized = re.sub(r'[^\w\s가-힣]', ' ', normalized)

    # 여러 공백을 하나로
    normalized = re.sub(r'\s+', ' ', normalized).strip()

    return normalized


def calculate_similarity(str1: str, str2: str) -> float:
    """
    두 문자열의 유사도 계산 (0.0 ~ 1.0)

    Args:
        str1: 첫 번째 문자열
        str2: 두 번째 문자열

    Returns:
        유사도 (0.0 ~ 1.0)
    """
    return SequenceMatcher(None, str1, str2).ratio()


def derive_search_title(folder_path: str, provided_metadata: Optional[Dict] = None) -> str:
    """유사 제품 검색에 쓸 타이틀을 결정한다.

    match_violations_to_products 가 실제 병합 판정에 쓰는 것과 **동일한** 규칙이어야
    한다. 그렇지 않으면 사전 검사(프론트/엔드포인트)와 실제 병합이 어긋나, 사전
    검사는 "중복 없음"이라고 했는데 매칭 단계에서 조용히 병합되는 일이 생긴다.

    규칙: provided_metadata.title 이 있으면 그것을, 없으면 폴더명 파싱 결과
    (software_name + 연도)를 쓴다.
    """
    if provided_metadata and provided_metadata.get('title'):
        return provided_metadata['title']

    parser = FilenameParser()
    folder_name = os.path.basename(folder_path)
    parsed_info = parser.parse(folder_name)
    software_name = parsed_info.get('software_name', folder_name)
    if parsed_info.get('year'):
        year = parsed_info['year']
        if year not in software_name:
            software_name = f"{software_name} {year}"
    return software_name


def find_similar_product(
    db: Session,
    title: str,
    vendor: str = None,
    similarity_threshold: float = 0.85
) -> Optional[Product]:
    """
    유사한 제품을 찾음

    Args:
        db: Database session
        title: 제품 타이틀
        vendor: 제조사 (있으면 더 정확한 매칭)
        similarity_threshold: 유사도 임계값 (기본 0.85)

    Returns:
        유사한 제품 또는 None
    """
    # 타이틀 정규화
    normalized_title = normalize_title(title)

    # 입력 타이틀에서 버전/연도 추출
    title_version = extract_version_from_title(title)

    # 모든 제품 가져오기 (추후 최적화 가능)
    all_products = db.query(Product).all()

    best_match = None
    best_similarity = 0.0

    for product in all_products:
        # 버전/연도 비교: 둘 다 버전이 있고, 같은 종류(연도 vs 연도, 점버전 vs
        # 점버전)인데 값이 다르면 다른 제품으로 판단. release_year 컬럼은 항상
        # 연도만 담고 있어 후보 쪽이 점버전("25.0")을 반환하면 종류가 달라지므로
        # 이 경우는 상충 증거로 보지 않고 비교를 건너뛴다.
        product_version = get_product_version_signature(product)
        if (
            title_version and product_version
            and _is_year_signature(title_version) == _is_year_signature(product_version)
            and title_version != product_version
        ):
            continue

        # 제품 타이틀 정규화
        product_normalized = normalize_title(product.title)

        # 유사도 계산
        similarity = calculate_similarity(normalized_title, product_normalized)

        # 제조사가 제공되고 일치하면 유사도 보너스
        if vendor and product.vendor:
            vendor_normalized = normalize_title(vendor)
            product_vendor_normalized = normalize_title(product.vendor)

            if vendor_normalized == product_vendor_normalized:
                similarity += 0.1  # 10% 보너스

        # 최고 유사도 업데이트
        if similarity > best_similarity:
            best_similarity = similarity
            best_match = product

    # 임계값 이상이면 매칭
    if best_similarity >= similarity_threshold:
        return best_match

    return None


async def match_violations_to_products(
    db: Session,
    violations: List[FilenameViolation],
    ai_provider: str,
    ai_model: str,
    api_key: str,
    skip_clarity_check: bool = False,
    provided_metadata: Optional[Dict] = None,
    force_new_product: bool = False,
    target_product_id: Optional[int] = None,
) -> dict:
    """
    Violation들을 Product/Version으로 매칭하는 통합 함수

    Args:
        db: Database session
        violations: 매칭할 Violation 목록
        ai_provider: AI 제공자 (openai, gemini 등)
        ai_model: AI 모델명
        api_key: API 키
        skip_clarity_check: True면 파일명 명확성 검사 건너뜀 (수동 매칭용)
        provided_metadata: 사전 생성된 메타데이터 (수동 매칭용, None이면 자동 생성)
        force_new_product: True면 유사도 기반 병합을 건너뛰고 항상 새 제품을 생성한다.
            (사용자가 "비슷해도 새 앱으로 등록"을 명시적으로 선택한 경우)
        target_product_id: 지정되면 유사도 추측 없이 그 id의 기존 제품에 버전만 추가한다.
            (v7/v8/v9 처럼 제목이 거의 같은 제품이 여러 개여도 정확히 그 제품에만 붙는다.
             기존 제품의 메타데이터는 덮어쓰지 않는다)

    Returns:
        {
            "matched": int,
            "failed": int,
            "errors": list,
            "products": list  # 생성/업데이트된 Product 목록
        }
    """
    results = {
        "matched": 0,
        "failed": 0,
        "errors": [],
        "products": [],
        "duplicates": []  # 중복 제품 정보
    }

    if not violations:
        return results

    parser = FilenameParser()
    generator = AIMetadataGenerator()
    generator.api_key = api_key
    generator.model = ai_model
    generator.provider = ai_provider

    # 1단계: 분할 압축 파일 필터링 (자동 매칭에만 적용)
    if not skip_clarity_check:
        filtered_violations = []
        for violation in violations:
            if parser.is_split_archive(violation.file_name):
                # 분할 압축 파일은 스킵 (검색된 목록에 남김)
                continue
            filtered_violations.append(violation)
    else:
        # 수동 매칭은 모든 파일 처리
        filtered_violations = violations

    # 2단계: folder_path별로 그룹화
    folder_groups = {}
    for violation in filtered_violations:
        if violation.folder_path not in folder_groups:
            folder_groups[violation.folder_path] = []
        folder_groups[violation.folder_path].append(violation)

    # 3단계: Product 생성 및 Version 매칭
    api_error_occurred = False  # API 오류 발생 시 나머지 폴더 건너뛰기
    api_error_info = None

    # 디스코드 알림 대상 수집 (커밋 성공한 항목만 담고, 함수 끝에서 한 번에 전송)
    # 루프 안에서 보내면 웹훅 rate limit에 걸리고, 롤백된 항목까지 공지될 수 있다
    notify_items = []

    for folder_path, violations_list in folder_groups.items():
        # API 오류(rate_limit, quota 등)가 발생했으면 나머지 폴더 건너뛰기
        if api_error_occurred:
            results["failed"] += len(violations_list)
            results["errors"].append(
                f"Skipped {folder_path}: API 오류로 인해 건너뜀 ({api_error_info.get('message', '')})"
            )
            continue

        try:
            # ===== 1단계: 기존 제품 확인 (AI 호출 전에 먼저 체크) =====
            # folder_path로 정확한 매칭
            existing_product = db.query(Product).filter(
                Product.folder_path == folder_path
            ).first()

            # 중복 제품 플래그
            is_duplicate = False
            duplicate_reason = None
            metadata = None

            # 디스코드 알림용 - 이번 폴더에서 실제로 새로 만들어진 것만 기록
            is_new_product = False
            new_version_names = []

            if existing_product:
                # 이미 등록된 폴더 → AI 호출 없이 Version만 추가
                product = existing_product
                logger.info(f"기존 제품 발견 (folder_path): {product.title} - {folder_path}")
            else:
                # ===== 2단계: 폴더명 파싱 및 유사 제품 검색 (AI 호출 전) =====
                folder_name = os.path.basename(folder_path)
                parsed_info = parser.parse(folder_name)
                software_name = parsed_info.get('software_name', folder_name)

                # 연도/버전 정보를 소프트웨어명에 포함 (예: "MS Office" → "MS Office 2003")
                # 버전별 제품 구분을 위해 필수 (Office 2003 vs Office 2007 등)
                if parsed_info.get('year'):
                    year = parsed_info['year']
                    if year not in software_name:
                        software_name = f"{software_name} {year}"

                # 유사 제품 검색 (자동/수동 매칭 모두 적용)
                search_title = software_name
                if provided_metadata and provided_metadata.get('title'):
                    search_title = provided_metadata['title']

                if target_product_id is not None:
                    # 사용자가 특정 기존 제품을 id로 명시 → 유사도 추측 없이 그 제품에 붙인다
                    similar_product = db.query(Product).filter(
                        Product.id == target_product_id
                    ).first()
                    if not similar_product:
                        results["failed"] += len(violations_list)
                        results["errors"].append(
                            f"선택한 제품을 찾을 수 없습니다 (id={target_product_id})"
                        )
                        continue
                elif force_new_product:
                    # "비슷해도 새 앱으로 등록" → 유사도 병합을 건너뛴다
                    similar_product = None
                else:
                    similar_product = find_similar_product(
                        db,
                        search_title,
                        provided_metadata.get('vendor') if provided_metadata else None
                    )

                if similar_product:
                    # 유사/지정 제품 발견 → AI 호출 없이 Version만 추가
                    product = similar_product
                    is_duplicate = True
                    if target_product_id is not None:
                        duplicate_reason = f"사용자가 선택한 기존 제품 '{similar_product.title}'에 버전을 추가했습니다."
                    else:
                        duplicate_reason = f"'{similar_product.title}' 제품과 유사하여 중복으로 판단되었습니다."
                    logger.info(f"기존 제품에 버전 추가: {search_title} → {similar_product.title}")
                else:
                    # ===== 3단계: 파일명 명확성 검사 (자동 매칭에만, AI 호출) =====
                    if not skip_clarity_check:
                        sample_filename = violations_list[0].file_name
                        try:
                            is_clear = await generator.is_filename_clear_for_matching(
                                sample_filename,
                                folder_name
                            )
                            if not is_clear:
                                # 불명확한 파일명은 검색된 목록에 남김 (스킵)
                                continue
                        except Exception as e:
                            # AI 판단 실패 시 안전하게 계속 진행
                            results["errors"].append(f"Clarity check failed for {folder_path}: {str(e)}")

                    # ===== 4단계: 새 제품 - 메타데이터 준비 =====
                    if provided_metadata:
                        # 수동 매칭: 사용자가 제공한 메타데이터 사용
                        metadata = provided_metadata
                    else:
                        # 자동 매칭: AI로 메타데이터 생성
                        ai_metadata = await generator.generate_detailed_metadata(software_name)

                        # AI 오류 확인 (rate_limit, quota 초과 등)
                        if ai_metadata.get('ai_error'):
                            error_type = ai_metadata['ai_error'].get('type', '')
                            error_msg = ai_metadata['ai_error'].get('message', '')

                            if error_type in FATAL_API_ERRORS:
                                # 치명적 API 오류: 현재 폴더 건너뛰고 나머지도 중단
                                api_error_occurred = True
                                api_error_info = ai_metadata['ai_error']
                                results["failed"] += len(violations_list)
                                results["errors"].append(
                                    f"AI API 오류 ({error_type}): {error_msg}"
                                )
                                logger.warning(f"AI API fatal error ({error_type}): {error_msg} - stopping remaining matches")
                                continue

                        # API 호출 간 짧은 딜레이 (rate limit 방지)
                        await asyncio.sleep(0.5)

                        # AI 메타데이터 필드명 → Product 모델 필드명 매핑
                        metadata = {
                            **ai_metadata,
                            # AI: description_short → Product: description
                            'description': ai_metadata.get('description_short') or ai_metadata.get('description', ''),
                            # AI: developer → Product: vendor
                            'vendor': ai_metadata.get('developer') or ai_metadata.get('vendor', ''),
                            # AI: description_detailed → Product: detailed_description
                            'detailed_description': ai_metadata.get('description_detailed') or ai_metadata.get('detailed_description')
                        }

                    # ===== 5단계: 새 Product 생성 =====
                    # 포터블 여부 감지 (parser의 포괄적 키워드 사용)
                    is_portable = False
                    if violations_list:
                        first_filename = violations_list[0].file_name
                        is_portable = FilenameParser._is_portable(first_filename, folder_path)

                    # release_year: AI가 응답한 release_year 필드를 최우선으로 쓰고,
                    # 없거나 형식이 잘못됐으면 title → folder_path 정규식 추출로 폴백
                    final_title = metadata.get('title', software_name)
                    release_year = (
                        FilenameParser.parse_ai_release_year(metadata.get('release_year'))
                        or FilenameParser.extract_release_year(final_title, folder_path)
                    )

                    if provided_metadata:
                        # 사용자 제공 메타데이터로 생성 (상세 필드 포함)
                        product = Product(
                            title=metadata.get('title', software_name),
                            subtitle=metadata.get('subtitle'),
                            description=metadata.get('description', f"{software_name} 소프트웨어"),
                            vendor=metadata.get('vendor', ''),
                            category=metadata.get('category', 'Utility'),
                            official_website=metadata.get('official_website'),
                            license_type=metadata.get('license_type'),
                            platform=metadata.get('platform'),
                            detailed_description=metadata.get('detailed_description'),
                            features=metadata.get('features'),
                            system_requirements=metadata.get('system_requirements'),
                            supported_formats=metadata.get('supported_formats'),
                            installation_info=metadata.get('installation_info'),
                            release_notes=metadata.get('release_notes'),
                            release_date=metadata.get('release_date'),
                            release_year=release_year,
                            icon_url=metadata.get('icon_url', ''),
                            screenshots=metadata.get('screenshots'),
                            folder_path=folder_path,
                            is_portable=is_portable
                        )
                    else:
                        # 자동 생성 메타데이터로 생성 (기본 필드만)
                        product = Product(
                            title=metadata.get('title', software_name),
                            description=metadata.get('description', f"{software_name} 소프트웨어"),
                            vendor=metadata.get('vendor', ''),
                            release_year=release_year,
                            category=metadata.get('category', 'Utility'),
                            icon_url=metadata.get('icon_url', ''),
                            folder_path=folder_path,
                            is_portable=is_portable
                        )

                    db.add(product)
                    db.flush()  # Get product ID
                    is_new_product = True

            # 수동 매칭: 기존 제품(folder_path 일치, 비중복)의 메타데이터 업데이트
            if existing_product and provided_metadata and not is_duplicate:
                if metadata is None:
                    metadata = provided_metadata
                if metadata.get('title'):
                    product.title = metadata['title']
                    if not product.release_year:
                        product.release_year = (
                            FilenameParser.parse_ai_release_year(metadata.get('release_year'))
                            or FilenameParser.extract_release_year(product.title, product.folder_path)
                        )
                if metadata.get('subtitle'):
                    product.subtitle = metadata['subtitle']
                if metadata.get('description'):
                    product.description = metadata['description']
                if metadata.get('vendor'):
                    product.vendor = metadata['vendor']
                if metadata.get('category'):
                    product.category = metadata['category']
                if metadata.get('official_website'):
                    product.official_website = metadata['official_website']
                if metadata.get('license_type'):
                    product.license_type = metadata['license_type']
                if metadata.get('platform'):
                    product.platform = metadata['platform']
                if metadata.get('detailed_description'):
                    product.detailed_description = metadata['detailed_description']
                if metadata.get('features'):
                    product.features = metadata['features']
                if metadata.get('system_requirements'):
                    product.system_requirements = metadata['system_requirements']
                if metadata.get('supported_formats'):
                    product.supported_formats = metadata['supported_formats']
                if metadata.get('installation_info'):
                    product.installation_info = metadata['installation_info']
                if metadata.get('release_notes'):
                    product.release_notes = metadata['release_notes']
                if metadata.get('release_date'):
                    product.release_date = metadata['release_date']
                if metadata.get('icon_url'):
                    product.icon_url = metadata['icon_url']
                if metadata.get('screenshots'):
                    product.screenshots = metadata['screenshots']

            # Version 생성
            for violation in violations_list:
                file_path_str = os.path.join(violation.folder_path, violation.file_name)

                # 이미 Version이 있는지 확인
                existing_version = db.query(Version).filter(
                    Version.file_path == file_path_str
                ).first()

                if not existing_version:
                    # Version 생성
                    parsed = parser.parse(violation.file_name)
                    version_name = parsed.get('version', 'Unknown')
                    version_portable = FilenameParser._is_portable(violation.file_name, file_path_str)

                    # 파일 크기 가져오기
                    file_size = 0
                    if os.path.exists(file_path_str):
                        file_size = os.path.getsize(file_path_str)

                    version = Version(
                        product_id=product.id,
                        file_name=violation.file_name,
                        file_path=file_path_str,
                        file_size=file_size,
                        version_name=version_name,
                        is_portable=version_portable
                    )

                    db.add(version)
                    db.flush()  # Get version ID
                    new_version_names.append(version_name or violation.file_name)

                    # Violation에 매칭 정보 저장
                    violation.product_id = product.id
                    violation.version_id = version.id
                else:
                    # 기존 Version이 있으면 해당 정보 연결
                    violation.product_id = existing_version.product_id
                    violation.version_id = existing_version.id

                # Violation을 해결됨으로 표시
                violation.is_resolved = True
                results["matched"] += 1

            db.commit()
            db.refresh(product)

            # 생성/업데이트된 Product 정보 추가
            product_info = {
                "id": product.id,
                "title": product.title,
                "description": product.description,
                "vendor": product.vendor,
                "category": product.category,
                "icon_url": product.icon_url,
                "folder_path": product.folder_path
            }

            results["products"].append(product_info)

            # 커밋이 끝난 뒤에만 알림 대상에 추가 (신규 제품 또는 새 버전이 있을 때만)
            if is_new_product or new_version_names:
                notify_items.append({
                    **product_info,
                    "is_new_product": is_new_product,
                    "versions": new_version_names,
                })

            # 중복 제품인 경우 duplicates에도 추가
            if is_duplicate:
                results["duplicates"].append({
                    **product_info,
                    "reason": duplicate_reason,
                    "original_folder": folder_path
                })

        except Exception as e:
            db.rollback()
            results["failed"] += len(violations_list)
            results["errors"].append(f"Failed to process {folder_path}: {str(e)}")

    # API 오류 정보를 결과에 포함
    if api_error_occurred and api_error_info:
        results["api_error"] = api_error_info

    # 캐시 무효화 (매칭이 완료되면 항상 실행)
    if results["matched"] > 0:
        invalidate_cache([
            "products_list:*",
            "products_recent:*",
            "products_by_category:*",
            "search_suggestions:*",
            "stats_overview:*",
            "stats_categories:*"
        ])

    # 디스코드 알림 전송 (모든 커밋 완료 후 백그라운드로 일괄 전송)
    # 커밋은 이미 끝났으므로 전송을 기다리지 않는다 - 기다리면 디스코드 응답
    # 지연이 그대로 스캔/매칭 API 응답 시간에 더해진다.
    # 내부에서 예외를 모두 처리하므로 매칭 결과에 영향을 주지 않는다
    if notify_items:
        discord_notifier.send_new_items_background(notify_items)

    return results
