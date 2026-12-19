import DOMPurify from 'dompurify'

/**
 * TinyMCE 로 작성된 리치 텍스트 HTML 을 v-html 로 렌더링하기 전에 정화한다.
 *
 * 배경 (보안): post.content(게시글 본문)와 product.installation_guide(설치 안내)는
 * TinyMCE 에서 입력된 HTML 을 v-html 로 그대로 출력한다. 게시글은 로그인한
 * 사용자라면 누구나 작성할 수 있고, JWT 는 localStorage 에 저장되므로, 정화 없이
 * 렌더링하면 저장형 XSS 로 관리자 계정까지 탈취될 수 있다.
 *
 * DOMPurify 로 렌더 시점에 정화하면 **이미 DB 에 저장된 악성 행까지** 안전해진다
 * (쓰기 시점 필터만으로는 과거 데이터를 막을 수 없다).
 *
 * 설정 방침: TinyMCE 에 media 플러그인이 켜져 있어 사용자가 동영상(YouTube/Vimeo
 * iframe, <video>)을 삽입할 수 있다. 그래서 정상 임베드는 **보존**하되,
 * <iframe> 의 src 는 알려진 동영상 호스트로만 제한한다(임의 iframe = XSS/클릭재킹).
 * <script>·on* 핸들러·javascript: URL 등 스크립트 실행 경로는 DOMPurify 가 제거한다.
 */

// iframe(동영상 임베드) 을 허용할 호스트. 그 외 호스트의 iframe 은 통째로 제거한다.
const ALLOWED_IFRAME_HOSTS = [
  'www.youtube.com',
  'youtube.com',
  'www.youtube-nocookie.com',
  'youtube-nocookie.com',
  'player.vimeo.com',
  'vimeo.com',
]

const CONFIG = {
  ALLOWED_TAGS: [
    'p', 'br', 'hr', 'span', 'div',
    'strong', 'b', 'em', 'i', 'u', 's', 'strike', 'sub', 'sup', 'mark', 'small',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'ul', 'ol', 'li',
    'blockquote', 'pre', 'code',
    'a',
    'img',
    'table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'caption', 'colgroup', 'col',
    'figure', 'figcaption',
    // TinyMCE media 플러그인 출력 (동영상 임베드)
    'video', 'audio', 'source', 'iframe',
  ],
  ALLOWED_ATTR: [
    'href', 'target', 'rel',
    'src', 'alt', 'title', 'width', 'height',
    'class', 'style',
    'colspan', 'rowspan', 'align',
    // 미디어 속성
    'controls', 'autoplay', 'loop', 'muted', 'playsinline', 'poster', 'preload', 'type',
    'frameborder', 'allow', 'allowfullscreen',
  ],
  // 링크/이미지 URL 스킴 허용목록: http(s)/mailto/tel/상대경로/data 이미지만.
  // javascript:, vbscript: 등은 제외된다.
  ALLOWED_URI_REGEXP: /^(?:(?:https?|mailto|tel):|[^a-z]|[a-z+.-]+(?:[^a-z+.:-]|$))/i,
  FORBID_TAGS: ['script', 'style', 'object', 'embed', 'form', 'input', 'button'],
  FORBID_ATTR: ['srcdoc'],  // iframe srcdoc 으로 임의 HTML 주입 방지
}

DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  const tag = node.tagName
  if (tag === 'A' && node.getAttribute('target') === '_blank') {
    // 탭 납치(window.opener) 방지
    node.setAttribute('rel', 'noopener noreferrer')
  }
  if (tag === 'IFRAME') {
    // src 가 동영상 호스트 허용목록에 없으면 iframe 자체를 제거한다.
    const src = node.getAttribute('src') || ''
    let host = ''
    try {
      host = new URL(src, window.location.origin).hostname
    } catch {
      host = ''
    }
    if (!ALLOWED_IFRAME_HOSTS.includes(host)) {
      node.parentNode && node.parentNode.removeChild(node)
      return
    }
    node.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-presentation')
  }
})

export function sanitizeHtml(dirty) {
  if (dirty == null) return ''
  return DOMPurify.sanitize(String(dirty), CONFIG)
}

export default sanitizeHtml
