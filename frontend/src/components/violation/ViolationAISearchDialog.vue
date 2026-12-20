<template>
  <div
    v-if="isOpen"
    class="fixed inset-0 z-50"
    @click.self="close"
  >
    <!-- Background overlay -->
    <div
      class="fixed inset-0 transition-opacity bg-gray-500 bg-opacity-75 dark:bg-gray-900 dark:bg-opacity-75"
      @click="close"
    ></div>

    <!-- Modal content — 모바일: 전체화면, 데스크톱: 중앙 정렬 -->
    <div class="fixed inset-0 sm:inset-4 md:inset-y-6 md:inset-x-0 md:mx-auto md:max-w-4xl flex flex-col bg-white dark:bg-gray-800 sm:rounded-2xl shadow-2xl overflow-hidden" style="max-height: 100vh; max-height: 100dvh;">
      <!-- Header -->
      <div class="bg-gradient-to-r from-blue-500 to-purple-600 px-4 sm:px-6 py-3 sm:py-4 flex-shrink-0">
        <div class="flex items-center justify-between">
          <h3 class="text-base sm:text-xl font-bold text-white flex items-center gap-2">
            <svg class="w-5 h-5 sm:w-6 sm:h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
            </svg>
            {{ t('violationAISearchDialog.title') }}
          </h3>
          <button
            @click="close"
            class="text-white hover:text-gray-200 transition-colors p-1.5 sm:p-2 hover:bg-white/10 rounded-lg"
          >
            <svg class="w-5 h-5 sm:w-6 sm:h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
      </div>

      <!-- 모바일 전용 액션 버튼 바 (헤더 바로 아래 - 항상 보임) -->
      <div class="sm:hidden flex-shrink-0 bg-gray-50 dark:bg-gray-700 px-4 py-2.5 border-b border-gray-200 dark:border-gray-600 flex items-center gap-2">
        <button
          @click="close"
          class="px-3 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-600 rounded-lg transition-colors text-sm whitespace-nowrap"
        >
          {{ t('violationAISearchDialog.cancel') }}
        </button>
        <div class="flex-1"></div>
        <!-- 중복 발견 시: AI 검색으로 새 제품 생성 버튼 -->
        <button
          v-if="showDuplicateWarning && duplicates.length > 0"
          @click="proceedWithAISearch"
          class="px-3 py-2 bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg transition-colors font-medium text-xs"
        >
          새 제품 생성
        </button>
        <!-- 등록 시 유사 제품 발견 → 선택 대기 (상단 버튼 숨기고 본문에서 선택) -->
        <template v-else-if="saveSimilar"></template>
        <!-- 메타데이터 완료 시: 제품 등록 버튼 -->
        <button
          v-else-if="metadata"
          @click="saveMetadata"
          :disabled="saving"
          class="px-4 py-2 bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 transition-colors font-medium disabled:opacity-50 disabled:cursor-not-allowed text-sm"
        >
          {{ saving ? t('violationAISearchDialog.saving') : t('violationAISearchDialog.createAndMatch') }}
        </button>
      </div>

      <!-- Body (스크롤 영역) -->
      <div class="flex-1 overflow-y-auto px-3 sm:px-6 py-4 sm:py-6">
          <!-- Violation Info -->
          <div class="mb-4 sm:mb-6 p-3 sm:p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-700 rounded-lg space-y-2 sm:space-y-2.5">
            <div class="flex items-center gap-2">
              <strong class="text-sm text-blue-900 dark:text-blue-300 whitespace-nowrap flex-shrink-0">{{ t('violationAISearchDialog.searchTarget') }}:</strong>
            </div>
            <div class="flex flex-col sm:flex-row sm:items-center gap-2">
              <input
                v-model="softwareName"
                type="text"
                :disabled="loading || checkingDuplicates"
                class="w-full sm:flex-1 min-w-0 text-sm px-2.5 py-2 sm:py-1 border border-blue-300 dark:border-blue-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-60 disabled:cursor-not-allowed"
                @keydown.enter.prevent="startAISearch"
              />
              <button
                @click="startAISearch"
                :disabled="loading || checkingDuplicates || !softwareName.trim()"
                class="w-full sm:w-auto flex-shrink-0 px-3 py-2 sm:py-1.5 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap flex items-center justify-center gap-1"
              >
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                재검색
              </button>
            </div>
            <p class="text-xs text-blue-700 dark:text-blue-400 truncate">
              <strong>{{ t('violationAISearchDialog.folder') }}:</strong> {{ violation?.folder_path || '' }}
            </p>
            <p class="text-xs text-blue-700 dark:text-blue-400 truncate">
              <strong>{{ t('violationAISearchDialog.file') }}:</strong> {{ violation?.file_name || '' }}
            </p>
          </div>

          <!-- 폴더 내 설명 파일 발견 (readme.txt, *.nfo, *.md 등) -->
          <div
            v-if="descriptionFiles.length > 0"
            class="mb-4 sm:mb-6 p-3 sm:p-4 bg-purple-50 dark:bg-purple-900/20 border border-purple-200 dark:border-purple-700 rounded-lg space-y-2"
          >
            <p class="text-sm font-medium text-purple-800 dark:text-purple-300">
              {{ t('violationAISearchDialog.descriptionFilesFound', { count: descriptionFiles.length }) }}
            </p>
            <div class="flex flex-wrap gap-2">
              <button
                v-for="file in descriptionFiles"
                :key="file.path"
                @click="generateFromDescriptionFile(file)"
                :disabled="generatingFromDescriptionFile"
                class="px-3 py-1.5 text-xs bg-purple-600 hover:bg-purple-700 text-white rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap"
              >
                {{ generatingFromDescriptionFile ? t('violationAISearchDialog.generating') : t('violationAISearchDialog.useDescriptionFile', { name: file.name }) }}
              </button>
            </div>
          </div>

          <!-- 검색 결과가 정확하지 않을 때: 공식 사이트 링크 / 설명 문서(PDF·TXT·MD)로 재확인 -->
          <!-- 기본은 접힘(모바일에서 시작 버튼/결과를 밀어내지 않도록). 헤더를 눌러 펼친다. -->
          <div class="mb-4 sm:mb-6 bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-700 rounded-lg overflow-hidden">
            <button
              type="button"
              @click="showSourceSection = !showSourceSection"
              class="w-full flex items-center justify-between gap-2 p-3 sm:p-4 text-left"
              :aria-expanded="showSourceSection"
            >
              <span class="min-w-0">
                <span class="block text-sm font-medium text-emerald-800 dark:text-emerald-300">
                  {{ t('violationAISearchDialog.provideSourceTitle') }}
                </span>
                <span class="block text-xs text-emerald-700 dark:text-emerald-400 mt-0.5">
                  {{ t('violationAISearchDialog.provideSourceHint') }}
                </span>
              </span>
              <svg
                class="w-5 h-5 flex-shrink-0 text-emerald-600 dark:text-emerald-400 transition-transform"
                :class="showSourceSection ? 'rotate-180' : ''"
                fill="none" stroke="currentColor" viewBox="0 0 24 24"
              >
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
              </svg>
            </button>
            <div v-show="showSourceSection" class="px-3 sm:px-4 pb-3 sm:pb-4 space-y-3">
              <!-- 공식 사이트 링크 -->
              <div class="flex flex-col sm:flex-row sm:items-center gap-2">
                <input
                  v-model="sourceUrl"
                  type="url"
                  inputmode="url"
                  :disabled="loading || generatingFromSource || generatingFromDescriptionFile"
                  :placeholder="t('violationAISearchDialog.sourceUrlPlaceholder')"
                  class="w-full sm:flex-1 min-w-0 text-sm px-2.5 py-2 sm:py-1.5 border border-emerald-300 dark:border-emerald-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 focus:ring-2 focus:ring-emerald-500 focus:border-transparent disabled:opacity-60 disabled:cursor-not-allowed"
                  @keydown.enter.prevent="generateFromUrl"
                />
                <button
                  @click="generateFromUrl"
                  :disabled="loading || generatingFromSource || generatingFromDescriptionFile || !sourceUrl.trim()"
                  class="w-full sm:w-auto flex-shrink-0 px-3 py-2 sm:py-1.5 text-xs font-medium bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap text-center"
                >
                  {{ generatingFromSource ? t('violationAISearchDialog.generating') : t('violationAISearchDialog.checkWithLink') }}
                </button>
              </div>
              <!-- 설명 문서 업로드 (PDF/TXT/MD) -->
              <div class="space-y-1.5">
                <input
                  ref="sourceFileInput"
                  type="file"
                  accept=".pdf,.txt,.md,text/plain,application/pdf"
                  class="hidden"
                  @change="onSourceFileSelected"
                />
                <button
                  @click="$refs.sourceFileInput.click()"
                  :disabled="loading || generatingFromSource || generatingFromDescriptionFile"
                  class="w-full sm:w-auto flex-shrink-0 px-3 py-2 sm:py-1.5 text-xs font-medium bg-white dark:bg-gray-700 text-emerald-700 dark:text-emerald-300 border border-emerald-300 dark:border-emerald-600 rounded-lg hover:bg-emerald-100 dark:hover:bg-emerald-900/40 transition-colors disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap flex items-center justify-center gap-1.5"
                >
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                  </svg>
                  {{ t('violationAISearchDialog.uploadDocument') }}
                </button>
                <span class="block text-xs text-emerald-700 dark:text-emerald-400">{{ t('violationAISearchDialog.uploadDocumentHint') }}</span>
              </div>
            </div>
          </div>

          <!-- 중복 검사 중 -->
          <div v-if="checkingDuplicates" class="flex flex-col items-center justify-center py-8 sm:py-12">
            <div class="animate-spin rounded-full h-12 w-12 sm:h-16 sm:w-16 border-b-2 border-yellow-500 dark:border-yellow-400 mb-4"></div>
            <p class="text-sm sm:text-base text-gray-600 dark:text-gray-400">중복 제품 확인 중...</p>
          </div>

          <!-- 중복 발견 -->
          <div v-else-if="showDuplicateWarning && duplicates.length > 0" class="space-y-4">
            <div class="p-3 sm:p-4 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-300 dark:border-yellow-600 rounded-lg">
              <div class="flex items-start gap-3">
                <svg class="w-5 h-5 text-yellow-600 dark:text-yellow-400 flex-shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                <div>
                  <p class="text-sm font-semibold text-yellow-800 dark:text-yellow-300">동일한 제품이 이미 등록되어 있습니다</p>
                  <p class="text-xs text-yellow-700 dark:text-yellow-400 mt-1">버전을 기존 제품에 추가하거나, AI 검색으로 새 제품을 생성할 수 있습니다.</p>
                </div>
              </div>
            </div>

            <!-- 중복 목록 -->
            <div class="border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
              <div
                v-for="(dup, idx) in duplicates"
                :key="dup.id"
                class="flex items-center justify-between p-3 sm:p-4 border-b border-gray-100 dark:border-gray-700 last:border-b-0 bg-white dark:bg-gray-800"
              >
                <div class="flex-1 min-w-0 mr-3">
                  <p class="text-sm font-medium text-gray-900 dark:text-gray-100 truncate">{{ dup.title }}</p>
                  <p class="text-xs text-gray-500 dark:text-gray-400 mt-0.5">{{ dup.vendor || '-' }} · {{ dup.category || '-' }}</p>
                </div>
                <button
                  @click="addVersionToProduct(dup)"
                  :disabled="addingVersion"
                  class="flex-shrink-0 px-3 py-1.5 text-xs bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-medium disabled:opacity-50 whitespace-nowrap"
                >
                  {{ addingVersion ? '추가 중...' : '버전 추가' }}
                </button>
              </div>
            </div>

            <!-- 데스크톱 버튼 -->
            <div class="hidden sm:flex justify-end gap-3 pt-2">
              <button
                @click="close"
                class="px-4 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors border border-gray-300 dark:border-gray-600"
              >
                {{ t('violationAISearchDialog.cancel') }}
              </button>
              <button
                @click="proceedWithAISearch"
                class="px-4 py-2 text-sm bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 transition-colors font-medium"
              >
                AI 검색으로 새 제품 생성
              </button>
            </div>
          </div>

          <!-- Loading -->
          <div v-else-if="loading" class="flex flex-col items-center justify-center py-8 sm:py-12">
            <div class="animate-spin rounded-full h-12 w-12 sm:h-16 sm:w-16 border-b-2 border-blue-600 dark:border-blue-400 mb-4"></div>
            <p class="text-sm sm:text-base text-gray-600 dark:text-gray-400">{{ t('violationAISearchDialog.generating') }}</p>
            <p class="text-xs sm:text-sm text-gray-500 dark:text-gray-500 mt-2">{{ t('violationAISearchDialog.maxTime') }}</p>
          </div>

          <!-- Error -->
          <div v-else-if="errorMessage" class="space-y-4">
            <div class="p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-lg">
              <div class="flex items-start gap-3">
                <svg class="w-5 h-5 text-red-500 mt-0.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                <div class="flex-1">
                  <p class="text-red-700 dark:text-red-400 font-medium">{{ errorMessage }}</p>
                  <p v-if="apiErrorDetail" class="text-sm text-red-600 dark:text-red-500 mt-1">{{ apiErrorDetail }}</p>
                </div>
              </div>
            </div>

            <!-- API Error Actions -->
            <div v-if="isApiError" class="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <button
                @click="testApiConnection"
                :disabled="testingApi"
                class="w-full px-3 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors text-sm flex items-center justify-center gap-2 disabled:opacity-50"
              >
                <svg v-if="testingApi" class="animate-spin w-4 h-4 flex-shrink-0" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                <svg v-else class="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                </svg>
                {{ t('violationAISearchDialog.testApiConnection') }}
              </button>
              <button
                @click="goToSettings"
                class="w-full px-3 py-2.5 bg-gray-600 hover:bg-gray-700 text-white rounded-lg transition-colors text-sm flex items-center justify-center gap-2"
              >
                <svg class="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                </svg>
                {{ t('violationAISearchDialog.goToSettings') }}
              </button>
              <button
                @click="startAISearch"
                class="w-full px-3 py-2.5 bg-green-600 hover:bg-green-700 text-white rounded-lg transition-colors text-sm flex items-center justify-center gap-2"
              >
                <svg class="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                {{ t('violationAISearchDialog.retry') }}
              </button>
            </div>

            <!-- API Test Result -->
            <div v-if="apiTestResult" class="p-4 rounded-lg" :class="apiTestResult.success ? 'bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-700' : 'bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-700'">
              <div class="flex items-start gap-3">
                <svg v-if="apiTestResult.success" class="w-5 h-5 text-green-500 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <svg v-else class="w-5 h-5 text-yellow-500 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                <div class="flex-1">
                  <p class="font-medium" :class="apiTestResult.success ? 'text-green-700 dark:text-green-400' : 'text-yellow-700 dark:text-yellow-400'">
                    {{ apiTestResult.message }}
                  </p>
                  <div class="text-sm mt-1" :class="apiTestResult.success ? 'text-green-600 dark:text-green-500' : 'text-yellow-600 dark:text-yellow-500'">
                    <p>Provider: {{ apiTestResult.provider }} | Model: {{ apiTestResult.model }}</p>
                    <p v-if="apiTestResult.rate_limit?.remaining_requests">
                      {{ t('violationAISearchDialog.remainingRequests') }}: {{ apiTestResult.rate_limit.remaining_requests }}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Success - Metadata Display -->
          <div v-else-if="metadata" class="space-y-4 sm:space-y-6">
            <!-- 등록 시 유사 제품 발견 → "기존 앱에 추가 / 새 앱으로 등록" 선택 -->
            <div
              v-if="saveSimilar"
              class="p-3 sm:p-4 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-300 dark:border-yellow-600 rounded-lg space-y-3"
            >
              <div class="flex items-start gap-3">
                <svg class="w-5 h-5 text-yellow-600 dark:text-yellow-400 flex-shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                <div class="min-w-0">
                  <p class="text-sm font-semibold text-yellow-800 dark:text-yellow-300">{{ t('violationAISearchDialog.similarFoundTitle') }}</p>
                  <p class="text-xs text-yellow-700 dark:text-yellow-400 mt-1">
                    {{ t('violationAISearchDialog.similarFoundHint', { title: saveSimilar.title }) }}
                  </p>
                  <p class="text-xs text-yellow-700 dark:text-yellow-400 mt-0.5">
                    {{ saveSimilar.vendor || '-' }} · {{ saveSimilar.category || '-' }}
                  </p>
                </div>
              </div>
              <div class="flex flex-col sm:flex-row sm:justify-end gap-2">
                <button
                  @click="addVersionToSimilar"
                  :disabled="saving"
                  class="w-full sm:w-auto px-4 py-2.5 sm:py-2 text-sm bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-medium disabled:opacity-50 disabled:cursor-not-allowed text-center"
                >
                  {{ saving ? t('violationAISearchDialog.saving') : t('violationAISearchDialog.addToExisting', { title: saveSimilar.title }) }}
                </button>
                <button
                  @click="registerAsNewProduct"
                  :disabled="saving"
                  class="w-full sm:w-auto px-4 py-2.5 sm:py-2 text-sm bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 transition-colors font-medium disabled:opacity-50 disabled:cursor-not-allowed text-center"
                >
                  {{ t('violationAISearchDialog.registerAsNew') }}
                </button>
              </div>
            </div>

            <div class="p-3 sm:p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-700 rounded-lg text-green-700 dark:text-green-400 text-sm">
              ✓ {{ t('violationAISearchDialog.generationComplete') }}
            </div>

            <!-- 신뢰도 배지 (규칙 기반 - AI 자체보고 아님) -->
            <div
              v-if="metadata.confidence?.level"
              class="flex items-center gap-2 p-3 rounded-lg border text-sm"
              :class="{
                'bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-700 text-green-700 dark:text-green-400': metadata.confidence.level === 'high',
                'bg-yellow-50 dark:bg-yellow-900/20 border-yellow-200 dark:border-yellow-700 text-yellow-700 dark:text-yellow-400': metadata.confidence.level === 'medium',
                'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-700 text-red-700 dark:text-red-400': metadata.confidence.level === 'low',
              }"
              :title="t('violationAISearchDialog.confidenceNote')"
            >
              <span class="font-medium">{{ t('violationAISearchDialog.confidenceLabel') }}:</span>
              <span>{{
                metadata.confidence.level === 'high' ? t('violationAISearchDialog.confidenceLevelHigh')
                  : metadata.confidence.level === 'medium' ? t('violationAISearchDialog.confidenceLevelMedium')
                  : t('violationAISearchDialog.confidenceLevelLow')
              }}</span>
              <span class="opacity-75">({{ metadata.confidence.percentage }}%)</span>
            </div>

            <!-- Metadata: 모바일 카드 / 데스크톱 테이블 -->
            <!-- 모바일 카드 레이아웃 -->
            <div class="sm:hidden space-y-2">
              <div
                v-for="(value, key) in filteredMetadata"
                :key="key"
                class="bg-gray-50 dark:bg-gray-700/50 rounded-lg p-3 border border-gray-100 dark:border-gray-600"
              >
                <p class="text-[10px] font-semibold text-gray-500 dark:text-gray-400 uppercase mb-1">{{ key }}</p>
                <div class="text-sm text-gray-900 dark:text-gray-200 break-words">
                  <!-- Array values -->
                  <div v-if="Array.isArray(value)" class="space-y-0.5">
                    <div v-for="(item, index) in value" :key="index" class="flex items-start">
                      <span class="text-blue-500 mr-1.5">•</span>
                      <span class="text-xs">{{ typeof item === 'object' ? JSON.stringify(item) : item }}</span>
                    </div>
                    <span v-if="value.length === 0" class="text-gray-400 text-xs">[ ]</span>
                  </div>
                  <!-- Objects -->
                  <div v-else-if="typeof value === 'object' && value !== null" class="space-y-0.5">
                    <div v-for="(v, k) in value" :key="k" class="text-xs">
                      <span class="font-medium text-gray-600 dark:text-gray-400">{{ k }}:</span>
                      <span class="ml-1">{{ typeof v === 'object' ? JSON.stringify(v) : v }}</span>
                    </div>
                  </div>
                  <!-- Empty values -->
                  <span v-else-if="value === '' || value === null" class="text-gray-400 text-xs">{{ t('violationAISearchDialog.empty') }}</span>
                  <!-- Normal values -->
                  <span v-else class="text-sm">{{ value }}</span>
                </div>
              </div>
            </div>

            <!-- 데스크톱 테이블 레이아웃 -->
            <div class="hidden sm:block border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
              <table class="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                <thead class="bg-gray-50 dark:bg-gray-700">
                  <tr>
                    <th class="px-4 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase w-1/4">{{ t('violationAISearchDialog.field') }}</th>
                    <th class="px-4 sm:px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-300 uppercase">{{ t('violationAISearchDialog.value') }}</th>
                  </tr>
                </thead>
                <tbody class="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
                  <tr v-for="(value, key) in filteredMetadata" :key="key">
                    <td class="px-4 sm:px-6 py-3 sm:py-4 whitespace-nowrap text-sm font-medium text-gray-900 dark:text-gray-200">
                      {{ key }}
                    </td>
                    <td class="px-4 sm:px-6 py-3 sm:py-4 text-sm text-gray-700 dark:text-gray-300">
                      <!-- Array values -->
                      <div v-if="Array.isArray(value)" class="space-y-1">
                        <div v-for="(item, index) in value" :key="index" class="flex items-start">
                          <span class="text-blue-500 mr-2">•</span>
                          <span>{{ typeof item === 'object' ? JSON.stringify(item) : item }}</span>
                        </div>
                        <span v-if="value.length === 0" class="text-gray-400">[ ]</span>
                      </div>
                      <!-- Objects -->
                      <div v-else-if="typeof value === 'object' && value !== null" class="bg-gray-50 dark:bg-gray-900 rounded p-3 text-xs">
                        <div v-for="(v, k) in value" :key="k" class="flex items-start">
                          <span class="font-semibold text-gray-600 dark:text-gray-400 mr-2">{{ k }}:</span>
                          <span>{{ typeof v === 'object' ? JSON.stringify(v) : v }}</span>
                        </div>
                      </div>
                      <!-- Empty values -->
                      <span v-else-if="value === '' || value === null" class="text-gray-400">{{ t('violationAISearchDialog.empty') }}</span>
                      <!-- Normal values -->
                      <span v-else>{{ value }}</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Image Manager (사용 안 함) -->
            <!--
            <ImageManager
              v-if="metadata"
              :product-id="999999"
              :product="metadata"
              :initial-search-query="aiSearchQuery"
              @update:logo="handleLogoUpdate"
              @update:screenshots="handleScreenshotsUpdate"
            />
            -->
          </div>

          <!-- Initial state -->
          <div v-else class="text-center py-8 sm:py-12">
            <svg class="w-12 h-12 sm:w-16 sm:h-16 mx-auto mb-4 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
            </svg>
            <p class="text-sm sm:text-base text-gray-600 dark:text-gray-400 mb-4">{{ t('violationAISearchDialog.startSearch') }}</p>
            <button
              @click="startAISearch"
              class="px-5 sm:px-6 py-2.5 sm:py-3 bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 transition-colors font-medium text-sm sm:text-base"
            >
              {{ t('violationAISearchDialog.startButton') }}
            </button>
          </div>
        </div>

      <!-- Footer (데스크톱 전용 - 모바일은 상단 버튼 바 사용) -->
      <div class="hidden sm:flex flex-shrink-0 bg-gray-50 dark:bg-gray-700 px-4 sm:px-6 py-3 sm:py-4 border-t border-gray-200 dark:border-gray-600 items-center gap-2 sm:gap-3">
        <button
          @click="close"
          class="px-3 sm:px-4 py-2 sm:py-2.5 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-600 rounded-lg transition-colors text-sm whitespace-nowrap"
        >
          {{ t('violationAISearchDialog.cancel') }}
        </button>
        <div class="flex-1"></div>
        <button
          v-if="metadata && !saveSimilar"
          @click="saveMetadata"
          :disabled="saving"
          class="flex-1 sm:flex-none px-4 sm:px-6 py-2 sm:py-2.5 bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 transition-colors font-medium disabled:opacity-50 disabled:cursor-not-allowed text-sm sm:text-base text-center"
        >
          {{ saving ? t('violationAISearchDialog.saving') : t('violationAISearchDialog.createAndMatch') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { metadataApi } from '../../api/metadata'
import { filenameViolationsApi } from '../../api/filenameViolations'
import { productsApi } from '../../api/products'
import { configApi } from '../../api/config'
import { scanApi } from '../../api/scan'
// import ImageManager from '../ImageManager.vue' // 사용 안 함
import { useDialog } from '../../composables/useDialog'

const router = useRouter()
const { t } = useI18n({ useScope: 'global' })
const { alert } = useDialog()

const props = defineProps({
  violation: {
    type: Object,
    default: null
  },
  isOpen: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'saved'])

const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const apiErrorDetail = ref('')
const isApiError = ref(false)
const testingApi = ref(false)
const apiTestResult = ref(null)
const metadata = ref(null)

// 폴더 내 설명 파일 재활용 (readme.txt, *.nfo, *.md 등)
const descriptionFiles = ref([])
const generatingFromDescriptionFile = ref(false)
// 사용자가 직접 제공하는 소스(공식 사이트 링크 / PDF·TXT·MD 업로드)로 재확인
const sourceUrl = ref('')
const generatingFromSource = ref(false)

// 중복 검사
const checkingDuplicates = ref(false)
const duplicates = ref([])
const showDuplicateWarning = ref(false)
const addingVersion = ref(false)

// 등록 시 유사 제품 처리
// - saveSimilar: 등록 직전 백엔드가 "유사 제품이 있다"고 알려오면 그 제품 정보를 담고,
//   사용자에게 "기존 앱에 추가 / 새 앱으로 등록"을 묻는 선택 UI를 띄운다.
// - forceNewProduct: 사용자가 "새 앱으로 등록"을 명시한 경우 true → 재질문 없이 새 제품 생성.
const saveSimilar = ref(null)
const forceNewProduct = ref(false)

// 모바일에서 "검색 결과가 정확하지 않나요?"(소스 제공) 영역은 기본 접힘 - 시작 버튼/결과를
// 화면 밖으로 밀어내지 않도록. 사용자가 펼치면 입력부가 보인다.
const showSourceSection = ref(false)

// AI 설정 (API 키는 서버가 config에서 직접 읽음 - 프론트에서 키를 보관하지 않음)
const aiProvider = ref('gemini')
const aiModel = ref('gemini-2.5-flash')
const useCustomPrompt = ref(false)
const customPromptOpenai = ref('')
const customPromptGemini = ref('')

// 소프트웨어 이름 (편집 가능한 ref)
const softwareName = ref('')

const extractSoftwareName = (violation) => {
  // 파일명을 검색어로 사용 (확장자 제거)
  if (violation?.file_name) {
    const name = violation.file_name
    const lastDot = name.lastIndexOf('.')
    return lastDot > 0 ? name.substring(0, lastDot) : name
  }
  // fallback: 폴더명 마지막 부분
  if (violation?.folder_path) {
    const parts = violation.folder_path.split('/')
    return parts[parts.length - 1] || ''
  }
  return ''
}

// 설정 로드 (API 키는 서버가 config에서 직접 읽으므로 provider/model만 로드)
onMounted(async () => {
  try {
    const response = await configApi.getSection('metadata')
    if (response.data) {
      aiProvider.value = response.data.aiProvider || 'gemini'
      aiModel.value = response.data.aiModel || 'gemini-2.5-flash'
      useCustomPrompt.value = !(response.data.useDefaultPrompt !== false)
      customPromptOpenai.value = response.data.customPromptOpenai || ''
      customPromptGemini.value = response.data.customPromptGemini || ''
    }
  } catch (error) {
    console.error('설정 로드 오류:', error)
  }
})

// 다이얼로그 열릴 때 softwareName 초기화 + 중복 검사 실행
watch(() => props.isOpen, async (isOpen) => {
  if (isOpen) {
    await nextTick() // props.violation이 완전히 반영될 때까지 대기
    softwareName.value = extractSoftwareName(props.violation)
    descriptionFiles.value = []
    sourceUrl.value = ''  // 이전에 입력한 링크가 남지 않도록 초기화
    saveSimilar.value = null
    forceNewProduct.value = false
    showSourceSection.value = false
    loadDescriptionFiles()
    if (!metadata.value && !checkingDuplicates.value) {
      checkDuplicates()
    }
  }
})

// 폴더 내 재활용 가능한 설명 파일 조회 (readme.txt, *.nfo, *.md 등)
const loadDescriptionFiles = async () => {
  if (!props.violation?.id) return
  try {
    const response = await filenameViolationsApi.getDescriptionFiles(props.violation.id)
    descriptionFiles.value = response.data.files || []
  } catch (error) {
    console.error('설명 파일 조회 오류:', error)
  }
}

// startAISearch(다이얼로그 오픈 시 자동 실행)와 generateFromDescriptionFile을
// 사용자가 겹쳐서 실행할 수 있으므로(예: 자동 AI 검색이 진행 중일 때 설명
// 파일 버튼을 클릭), 나중에 끝난 요청이 먼저 끝난 요청의 결과를 덮어쓰지
// 않도록 순번 토큰으로 "가장 최근에 시작된 요청"만 상태를 쓰도록 가드한다.
let resultToken = 0

// 감지된 설명 파일의 원문만 근거로 메타데이터 생성 (일반 AI 검색을 덮어씀)
// showDuplicateWarning은 그대로 두어, 중복 경고가 떠 있으면 사용자가 그 경고를
// 먼저 처리하도록 함 (여기서 지우면 "기존 제품에 버전 추가" 선택지를 잃음)
// 소스(설명파일 경로 / URL / 업로드 파일) 하나로 메타데이터를 재생성하는 공용 러너.
// 세 진입점(설명파일 버튼, URL 입력, 파일 업로드)이 결과 처리 로직을 공유한다.
const runSourceGeneration = async (source, busyRef) => {
  if (!props.violation?.id || busyRef.value) return

  const myToken = ++resultToken
  busyRef.value = true
  loading.value = true          // 본문에 진행 스피너 표시 (업로드/생성 중 피드백)
  errorMessage.value = ''
  isApiError.value = false
  // 사전 중복 경고가 떠 있으면 생성 결과(성공/에러)가 그 아래 가려져 보이지 않는다.
  // 소스 기반 재확인을 시작하면 경고/선택 UI를 치우고 결과를 전면에 보여준다.
  showDuplicateWarning.value = false
  duplicates.value = []
  saveSimilar.value = null

  try {
    const response = await filenameViolationsApi.generateMetadataFromSource(props.violation.id, source)
    if (myToken !== resultToken) return // 이후에 시작된 다른 요청이 이미 결과를 표시함

    if (response.data.success && response.data.metadata) {
      loading.value = false
      metadata.value = response.data.metadata
    } else {
      loading.value = false
      errorMessage.value = response.data.error || t('violationAISearchDialog.generateFailed')
    }
  } catch (error) {
    if (myToken !== resultToken) return
    console.error('소스 기반 생성 오류:', error)
    loading.value = false
    errorMessage.value = error.response?.data?.detail || t('violationAISearchDialog.generateFailed')
    isApiError.value = true
  } finally {
    busyRef.value = false
  }
}

// 폴더에서 자동 감지된 설명 파일로 생성
const generateFromDescriptionFile = (file) => {
  runSourceGeneration({ descriptionFilePath: file.path }, generatingFromDescriptionFile)
}

// 사용자가 붙여넣은 공식 사이트 링크로 생성
const generateFromUrl = () => {
  const url = sourceUrl.value.trim()
  if (!url) return
  if (!/^https?:\/\//i.test(url)) {
    errorMessage.value = t('violationAISearchDialog.invalidUrl')
    isApiError.value = true
    return
  }
  runSourceGeneration({ url }, generatingFromSource)
}

// 사용자가 업로드한 설명 문서(PDF/TXT/MD)로 생성
const MAX_UPLOAD_BYTES = 50 * 1024 * 1024 // 백엔드 MAX_UPLOAD_BYTES 와 동일(50MB)

const onSourceFileSelected = (event) => {
  const file = event.target.files && event.target.files[0]
  event.target.value = '' // 같은 파일 재선택도 change 가 발생하도록 먼저 초기화
  if (!file) return
  if (file.size > MAX_UPLOAD_BYTES) {
    errorMessage.value = t('violationAISearchDialog.fileTooLarge')
    isApiError.value = false
    showDuplicateWarning.value = false
    saveSimilar.value = null
    return
  }
  runSourceGeneration({ file }, generatingFromSource)
}

// violation이 바뀌면 softwareName + 설명 파일 목록 재초기화
// (다이얼로그 인스턴스가 재사용되며 violation prop만 바뀌는 경우, 이전
// 폴더의 설명 파일 목록이 남아있으면 엉뚱한 폴더의 파일로 생성될 수 있음)
watch(() => props.violation, (newViolation) => {
  softwareName.value = extractSoftwareName(newViolation)
  descriptionFiles.value = []
  sourceUrl.value = ''  // 항목이 바뀌면 이전 링크 제거
  saveSimilar.value = null
  forceNewProduct.value = false
  showSourceSection.value = false
  if (props.isOpen) {
    loadDescriptionFiles()
  }
})

// AI 결과의 title + 주요 버전으로 이미지 검색어 구성
const aiSearchQuery = computed(() => {
  if (!metadata.value) return softwareName.value
  const title = metadata.value.title || softwareName.value
  const version = metadata.value.parsed_info?.version || ''
  // 주요 버전만 사용 (v16.0.0 → v16)
  const majorVersion = version.replace(/^(v?\d+).*/, '$1')
  return majorVersion ? `${title} ${majorVersion}` : title
})

const filteredMetadata = computed(() => {
  if (!metadata.value) return {}

  const filtered = {}
  const excludeKeys = ['ai_raw_response', 'ai_provider', 'parsed_info', 'confidence', 'crawl_info', 'screenshots', 'icon_url']

  for (const [key, value] of Object.entries(metadata.value)) {
    if (!excludeKeys.includes(key)) {
      filtered[key] = value
    }
  }

  return filtered
})

const checkDuplicates = async () => {
  if (!props.violation?.id) {
    // id 가 없으면 중복 검사를 건너뛰고, 사용자가 버튼으로 시작하도록 둔다.
    return
  }

  checkingDuplicates.value = true
  duplicates.value = []
  showDuplicateWarning.value = false

  try {
    // 백엔드와 동일한 로직으로 중복 검사 (folder_path 정확매칭 → 유사도 매칭)
    const response = await filenameViolationsApi.findSimilarProducts(props.violation.id)
    const found = response.data.similar_products || []

    if (found.length > 0) {
      duplicates.value = found
      showDuplicateWarning.value = true
    }
    // 중복이 없으면 자동으로 AI 검색을 시작하지 않는다.
    // 초기 화면(Initial state)의 'AI 검색 시작' 버튼을 사용자가 눌러야 매칭된다.
  } catch (error) {
    console.error('중복 검사 오류:', error)
    // 검사 실패 시에도 자동 매칭하지 않고 초기 화면을 그대로 둔다.
  } finally {
    checkingDuplicates.value = false
  }
}

const proceedWithAISearch = () => {
  // 사용자가 사전 중복 경고에서 "새 제품 생성"을 명시적으로 선택 → 이후 등록 시
  // 유사 제품이 있어도 재질문/병합 없이 새 제품으로 만든다.
  forceNewProduct.value = true
  showDuplicateWarning.value = false
  duplicates.value = []
  startAISearch()
}

const addVersionToProduct = async (targetProduct) => {
  if (!props.violation?.id) return

  addingVersion.value = true
  try {
    // id 로 대상 제품을 직접 지정한다. (제목만 넘기면 백엔드가 유사도로 다시 찾는데,
    // v7/v8/v9 처럼 제목이 거의 같은 제품이 여럿이면 엉뚱한 제품에 붙을 수 있다)
    const response = await filenameViolationsApi.createProductWithMetadata(
      props.violation.id,
      { title: targetProduct.title },
      { targetProductId: targetProduct.id }
    )
    if (response.data.success) {
      emit('saved', response.data)
      close()
    } else {
      errorMessage.value = response.data.error || '버전 추가에 실패했습니다.'
    }
  } catch (error) {
    console.error('Version add error:', error)
    errorMessage.value = error.response?.data?.detail || '버전 추가에 실패했습니다.'
  } finally {
    addingVersion.value = false
  }
}

const testApiConnection = async () => {
  testingApi.value = true
  apiTestResult.value = null

  try {
    const response = await scanApi.testAiApi()
    apiTestResult.value = response.data
  } catch (error) {
    console.error('API test error:', error)
    apiTestResult.value = {
      success: false,
      provider: aiProvider.value,
      model: aiModel.value,
      message: error.response?.data?.detail || t('violationAISearchDialog.apiTestFailed')
    }
  } finally {
    testingApi.value = false
  }
}

const goToSettings = () => {
  close()
  router.push('/settings?section=metadata')
}

const startAISearch = async () => {
  if (!softwareName.value) {
    errorMessage.value = t('violationAISearchDialog.noSoftwareName')
    return
  }

  const myToken = ++resultToken
  loading.value = true
  errorMessage.value = ''
  apiErrorDetail.value = ''
  isApiError.value = false
  apiTestResult.value = null
  metadata.value = null
  // 사전 중복 경고/선택 UI가 떠 있으면 로딩/결과가 그 아래 가려진다 → 검색 시작 시 치운다.
  showDuplicateWarning.value = false
  duplicates.value = []
  saveSimilar.value = null

  try {
    // 설정을 다시 확인 (최신 설정 반영) - 키는 서버가 config에서 직접 읽으므로 provider/model만 갱신
    const configResponse = await configApi.getSection('metadata')
    if (configResponse.data) {
      aiProvider.value = configResponse.data.aiProvider || 'gemini'
      aiModel.value = configResponse.data.aiModel || 'gemini-2.5-flash'
      useCustomPrompt.value = !(configResponse.data.useDefaultPrompt !== false)
      customPromptOpenai.value = configResponse.data.customPromptOpenai || ''
      customPromptGemini.value = configResponse.data.customPromptGemini || ''
    }

    // 현재 provider에 맞는 커스텀 프롬프트 선택
    const customPrompt = aiProvider.value === 'openai' ? customPromptOpenai.value : customPromptGemini.value

    // 메타데이터 생성 요청 (API 키는 서버가 config에서 직접 읽음)
    const response = await metadataApi.testGeneration(
      softwareName.value.trim(),
      {
        aiProvider: aiProvider.value,
        aiModel: aiModel.value,
        useCustomPrompt: useCustomPrompt.value,
        customPrompt: useCustomPrompt.value ? customPrompt : null
      }
    )

    if (myToken !== resultToken) return // 이후에 시작된 다른 요청(설명 파일 등)이 이미 결과를 표시함

    if (response.data.success) {
      if (response.data.metadata) {
        // AI 에러가 있는 경우 확인
        if (response.data.metadata.ai_error) {
          const aiError = response.data.metadata.ai_error
          isApiError.value = true
          errorMessage.value = aiError.message || t('violationAISearchDialog.apiError')
          apiErrorDetail.value = aiError.detail || ''

          // 에러 유형에 따른 추가 안내
          if (aiError.type === 'rate_limit') {
            apiErrorDetail.value = t('violationAISearchDialog.rateLimitHint')
          } else if (aiError.type === 'insufficient_quota') {
            apiErrorDetail.value = t('violationAISearchDialog.quotaHint')
          } else if (aiError.type === 'invalid_api_key' || aiError.type === 'api_key_blocked') {
            apiErrorDetail.value = t('violationAISearchDialog.apiKeyHint')
          }
        } else {
          metadata.value = response.data.metadata
        }
      } else {
        errorMessage.value = t('violationAISearchDialog.metadataNotFound')
      }
    } else {
      errorMessage.value = response.data.error || t('violationAISearchDialog.generateFailed')
      isApiError.value = true
    }
  } catch (error) {
    console.error('AI search error:', error)
    isApiError.value = true

    if (error.response?.status === 403) {
      errorMessage.value = t('violationAISearchDialog.noPermission')
    } else if (error.response?.status === 429) {
      errorMessage.value = t('violationAISearchDialog.rateLimitError')
      apiErrorDetail.value = t('violationAISearchDialog.rateLimitHint')
    } else if (error.response?.status === 401) {
      errorMessage.value = t('violationAISearchDialog.invalidApiKey')
      apiErrorDetail.value = t('violationAISearchDialog.apiKeyHint')
    } else {
      errorMessage.value = t('violationAISearchDialog.searchError')
      apiErrorDetail.value = error.message || ''
    }
  } finally {
    loading.value = false
  }
}

const saveMetadata = async () => {
  if (!metadata.value || !props.violation?.id) return

  saving.value = true
  errorMessage.value = '' // 이전 에러 초기화

  try {
    // 값이 있는지 확인하는 헬퍼 함수
    const hasValue = (value) => {
      if (value === null || value === undefined) return false
      if (typeof value === 'string') return value.trim().length > 0
      if (Array.isArray(value)) return value.length > 0
      if (typeof value === 'object') return Object.keys(value).length > 0
      return true
    }

    // AI 메타데이터 필드명 → 백엔드 스키마 필드명 매핑 (빈 값 제거)
    const mappedMetadata = {}

    // 기본 필드
    if (hasValue(metadata.value.title)) mappedMetadata.title = metadata.value.title
    if (hasValue(metadata.value.subtitle)) mappedMetadata.subtitle = metadata.value.subtitle
    if (hasValue(metadata.value.category)) mappedMetadata.category = metadata.value.category
    if (hasValue(metadata.value.icon_url)) mappedMetadata.icon_url = metadata.value.icon_url

    // AI: description_short → Backend: description
    const description = metadata.value.description_short || metadata.value.description
    if (hasValue(description)) mappedMetadata.description = description

    // AI: developer → Backend: vendor
    const vendor = metadata.value.developer || metadata.value.vendor
    if (hasValue(vendor)) mappedMetadata.vendor = vendor

    // AI: description_detailed → Backend: detailed_description
    const detailedDesc = metadata.value.description_detailed || metadata.value.detailed_description
    if (hasValue(detailedDesc)) mappedMetadata.detailed_description = detailedDesc

    // 확장 필드
    if (hasValue(metadata.value.official_website)) mappedMetadata.official_website = metadata.value.official_website
    if (hasValue(metadata.value.license_type)) mappedMetadata.license_type = metadata.value.license_type
    if (hasValue(metadata.value.platform)) mappedMetadata.platform = metadata.value.platform
    if (hasValue(metadata.value.features)) mappedMetadata.features = metadata.value.features
    if (hasValue(metadata.value.system_requirements)) mappedMetadata.system_requirements = metadata.value.system_requirements
    if (hasValue(metadata.value.supported_formats)) mappedMetadata.supported_formats = metadata.value.supported_formats
    if (hasValue(metadata.value.release_notes)) mappedMetadata.release_notes = metadata.value.release_notes
    if (hasValue(metadata.value.release_date)) mappedMetadata.release_date = metadata.value.release_date
    if (hasValue(metadata.value.release_year)) mappedMetadata.release_year = metadata.value.release_year
    if (hasValue(metadata.value.installation_info)) mappedMetadata.installation_info = metadata.value.installation_info
    if (hasValue(metadata.value.screenshots)) mappedMetadata.screenshots = metadata.value.screenshots

    // Create product from violation with AI metadata
    // forceNewProduct 가 아니면 confirm_similar=true 로 보내, 유사 제품이 있으면
    // 백엔드가 병합하지 않고 needs_confirmation 을 돌려주도록 한다.
    const response = await filenameViolationsApi.createProductWithMetadata(
      props.violation.id,
      mappedMetadata,
      { confirmSimilar: !forceNewProduct.value, forceNewProduct: forceNewProduct.value }
    )

    if (response.data.needs_confirmation) {
      // 유사 제품 발견 → 사용자에게 "기존 앱에 추가 / 새 앱으로 등록" 선택을 띄운다.
      saveSimilar.value = response.data.similar_product
      saving.value = false
      return
    }

    if (response.data.success) {
      // 알림은 부모(FilenameViolations.vue handleAIMatchingSaved)에서 처리
      emit('saved', response.data)
      close()
    } else {
      errorMessage.value = response.data.error || t('violationAISearchDialog.createProductFailed')
      await alert.error(errorMessage.value)
    }
  } catch (error) {
    console.error('Save metadata error:', error)
    console.error('Error response:', error.response)

    let errorMsg = t('violationAISearchDialog.createProductFailed')

    if (error.response?.data?.detail) {
      if (typeof error.response.data.detail === 'string') {
        errorMsg = error.response.data.detail
      } else if (Array.isArray(error.response.data.detail)) {
        errorMsg = error.response.data.detail.map(e => e.msg || e.message || JSON.stringify(e)).join(', ')
      } else {
        errorMsg = JSON.stringify(error.response.data.detail)
      }
    } else if (error.message) {
      errorMsg = error.message
    }

    errorMessage.value = errorMsg
    await alert.error(errorMsg)
  } finally {
    saving.value = false
  }
}

// 유사 제품 선택: "새 앱으로 등록" → 재질문 없이 새 제품 생성 (생성한 메타데이터 그대로 사용)
const registerAsNewProduct = () => {
  forceNewProduct.value = true
  saveSimilar.value = null
  saveMetadata()
}

// 유사 제품 선택: "기존 앱에 버전 추가" → 그 제품 id 로 버전만 추가 (메타데이터 덮어쓰지 않음)
const addVersionToSimilar = async () => {
  const target = saveSimilar.value
  if (!target || !props.violation?.id) return

  saving.value = true
  errorMessage.value = ''
  try {
    const response = await filenameViolationsApi.createProductWithMetadata(
      props.violation.id,
      { title: target.title },
      { targetProductId: target.id }
    )
    if (response.data.success) {
      emit('saved', response.data)
      close()
    } else {
      errorMessage.value = response.data.error || t('violationAISearchDialog.createProductFailed')
      await alert.error(errorMessage.value)
    }
  } catch (error) {
    console.error('Add version to similar error:', error)
    errorMessage.value = error.response?.data?.detail || t('violationAISearchDialog.createProductFailed')
    await alert.error(errorMessage.value)
  } finally {
    saving.value = false
    saveSimilar.value = null
  }
}

// Helper function to convert full URL to relative path
const toRelativePath = (url) => {
  if (!url) return url
  // http://localhost:8110/static/icons/1.png → /static/icons/1.png
  // https://app.nuripc.kr/static/icons/1.png → /static/icons/1.png
  if (url.includes('/static/')) {
    const afterStatic = url.split('/static/')[1].split('?')[0]
    return '/static/' + afterStatic
  }
  return url
}

// Image update handlers
const handleLogoUpdate = (iconUrl) => {
  if (metadata.value) {
    // Convert full URL to relative path before saving
    const relativePath = toRelativePath(iconUrl)
    console.log('Logo saved from dialog', { icon_url: relativePath })
    metadata.value = {
      ...metadata.value,
      icon_url: relativePath
    }
  }
}

const handleScreenshotsUpdate = (screenshots) => {
  if (metadata.value) {
    // Convert full URLs to relative paths
    const normalizedScreenshots = screenshots.map(s => {
      if (typeof s === 'string') {
        return { type: 'local', url: toRelativePath(s) }
      } else {
        return { ...s, url: toRelativePath(s.url) }
      }
    })
    console.log('Screenshots saved from dialog', { count: normalizedScreenshots.length })
    metadata.value = {
      ...metadata.value,
      screenshots: normalizedScreenshots
    }
  }
}

const close = () => {
  metadata.value = null
  errorMessage.value = ''
  apiErrorDetail.value = ''
  isApiError.value = false
  apiTestResult.value = null
  checkingDuplicates.value = false
  duplicates.value = []
  showDuplicateWarning.value = false
  addingVersion.value = false
  saveSimilar.value = null
  forceNewProduct.value = false
  showSourceSection.value = false
  emit('close')
}
</script>
