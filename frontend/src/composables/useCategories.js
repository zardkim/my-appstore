import { ref } from 'vue'
import { configApi } from '../api/config'

/**
 * 카테고리 목록의 단일 출처.
 *
 * 카테고리는 설정 > 카테고리 관리에서 사용자가 편집하며 config.json 에 저장된다.
 * 따라서 화면에 보이는 이름은 **항상 config 의 label** 이어야 한다.
 *
 * 예전에는 화면마다 구현이 따로 있었다:
 *   ProductDetail   config label            (정상)
 *   ProductCard     config label + 모듈 캐시 (정상)
 *   Settings        config label            (정상)
 *   Discover        목록을 하드코딩 + t('categories.<name>')   ← 어긋남
 *   Home            t('categories.<name>')                    ← 어긋남
 *
 * 그 결과 설정에서 라벨을 바꾸거나 카테고리를 추가해도 스토어에는 반영되지 않았다.
 * (기본 설정 기준으로도 Mac/Backup/Business/Engineering/Theme 5개의 이름이 달랐고,
 *  Portable 은 스토어 목록에 아예 없었다)
 *
 * i18n 의 categories.* 키는 **폴백으로만** 쓴다. config 에 label 이 없는
 * 카테고리를 위한 것이다.
 */

// 모듈 레벨 캐시 — 화면을 옮겨 다녀도 매번 다시 받지 않는다.
let cache = null
// 동시에 여러 컴포넌트가 마운트될 때 요청이 중복되지 않도록 공유한다.
let inflight = null

const categories = ref([])

async function fetchCategories() {
  const res = await configApi.getSection('categories')
  const list = Array.isArray(res.data) ? res.data : []
  return list.filter((c) => c && c.name)
}

export function useCategories(t) {
  /** config 의 label 우선, 없으면 i18n, 없으면 name 그대로. */
  const getCategoryLabel = (name) => {
    if (!name) return ''
    const found = categories.value.find((c) => c.name === name)
    if (found?.label) return found.label

    if (typeof t === 'function') {
      const key = `categories.${name}`
      const translated = t(key)
      // vue-i18n 은 키가 없으면 키 문자열을 그대로 돌려준다
      if (translated && translated !== key) return translated
    }
    return name
  }

  const getCategoryIcon = (name) => {
    const found = categories.value.find((c) => c.name === name)
    return found?.icon || '📦'
  }

  /**
   * @param {boolean} force true 면 캐시를 무시하고 다시 받는다
   *   (설정에서 카테고리를 저장한 직후 등)
   */
  const loadCategories = async (force = false) => {
    if (!force && cache) {
      categories.value = cache
      return cache
    }
    if (!force && inflight) {
      const list = await inflight
      categories.value = list
      return list
    }

    inflight = fetchCategories()
    try {
      const list = await inflight
      cache = list
      categories.value = list
      return list
    } catch (e) {
      // 목록을 못 받아도 화면은 떠야 한다. getCategoryLabel 이 i18n/name 으로
      // 폴백하므로 빈 목록이어도 제품 카드의 카테고리는 이름으로 표시된다.
      console.error('카테고리 목록 조회 실패:', e)
      if (!cache) {
        cache = []
        categories.value = []
      }
      return categories.value
    } finally {
      inflight = null
    }
  }

  return { categories, getCategoryLabel, getCategoryIcon, loadCategories }
}

/** 설정에서 카테고리를 저장한 뒤 호출해 캐시를 버린다. */
export function invalidateCategoryCache() {
  cache = null
  inflight = null
}
