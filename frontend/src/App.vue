<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

type Issue = { id: number; title: string; url: string | null; published: string; model?: string | boolean | null }
const topics = {
  all: '全部', politics: '政治', business: '商业', technology: '科技', science: '科学',
  environment: '环境', health: '健康', society: '社会', culture: '文化', sports: '体育', other: '其他',
}
type Topic = keyof typeof topics
type Story = {
  title: string; title_zh?: string; why?: string; summary: string
  score: number | null; url: string | null; source: string | null
  published?: string; language?: string
  additional_reports?: number | null
  event_id?: string
  related?: { url: string; source: string }[]
  topic: Exclude<Topic, 'all'>
}
type IssueDetail = Issue & { stories: Story[] }
type Snapshot = { issues: IssueDetail[]; headlines: Story[] }
const staticMode = import.meta.env.MODE === 'snapshot'
let snapshotRequest: Promise<Snapshot> | undefined

function getSnapshot() {
  snapshotRequest ??= get<Snapshot>(`${import.meta.env.BASE_URL}news.json`).catch(error => {
    snapshotRequest = undefined
    throw error
  })
  return snapshotRequest
}

const issues = ref<Issue[]>([])
const headlines = ref<Story[]>([])
const hasHeadlines = ref(false)
const headlineTopic = ref<Topic | null>('all')
const moreHeadlines = ref(false)
const headlinesLoading = ref(false)
const headlinesError = ref(false)
const headlinePageSize = 50
let headlineRequest = 0
const active = ref<IssueDetail | null>(null)
const selected = ref<number | null>(null)
const loading = ref(true)
const error = ref('')
const order = ref<'original' | 'score' | 'coverage' | 'latest'>('original')
const topic = ref<Topic>('all')
const mobileChartOpen = ref(false)
const lowerScore = ref(0)
const upperScore = ref(10)
const showingHeadlines = computed(() => selected.value === 0)
const categoryStories = computed(() => {
  const entries = (showingHeadlines.value ? headlines.value : active.value?.stories ?? [])
    .map((story, index) => ({ story, index }))
  return topic.value === 'all' ? entries : entries.filter(({ story }) => (story.topic ?? 'other') === topic.value)
})
const eventCounts = computed(() => {
  const counts = new Map<string, number>()
  for (const { story } of categoryStories.value) {
    if (story.event_id) counts.set(story.event_id, (counts.get(story.event_id) ?? 0) + 1)
  }
  return counts
})
const stories = computed(() => {
  if (showingHeadlines.value) return categoryStories.value
  const entries = categoryStories.value.filter(({ story }) => story.score != null && story.score >= lowerScore.value && story.score <= upperScore.value)
  if (order.value === 'score') entries.sort((a, b) => (b.story.score ?? 0) - (a.story.score ?? 0))
  if (order.value === 'latest') entries.sort((a, b) => (b.story.published ?? '').localeCompare(a.story.published ?? ''))
  if (order.value === 'coverage') {
    entries.sort((a, b) => (coverage(b.story) ?? -1) - (coverage(a.story) ?? -1))
  }
  return entries
})
function coverage(story: Story) {
  if (story.event_id) return (eventCounts.value.get(story.event_id) ?? 1) - 1
  return story.additional_reports ?? story.related?.length
}
const hasCoverage = computed(() => categoryStories.value.some(({ story }) => coverage(story) != null))

const visibleRows = computed(() => {
  const rows: { story: Story; index: number; reports: Story[] }[] = []
  const groups = new Map<string, (typeof rows)[number]>()
  for (const entry of stories.value) {
    const key = showingHeadlines.value ? undefined : entry.story.event_id
    const group = key ? groups.get(key) : undefined
    if (group) {
      if ((entry.story.score ?? 0) > (group.story.score ?? 0)) {
        group.reports.push(group.story)
        group.story = entry.story
      } else {
        group.reports.push(entry.story)
      }
      continue
    }
    const row = { ...entry, reports: [] }
    rows.push(row)
    if (key) groups.set(key, row)
  }
  return rows
})

function selectTopic(value: Topic) {
  if (topic.value === value) return
  topic.value = value
  lowerScore.value = value === 'technology' ? 4 : 0
  upperScore.value = 10
  if (showingHeadlines.value) void loadHeadlines()
}

function updateScore(event: Event, bound: 'lower' | 'upper') {
  const slider = event.target as HTMLInputElement
  if (bound === 'lower') {
    lowerScore.value = Math.min(upperScore.value, slider.valueAsNumber)
    slider.valueAsNumber = lowerScore.value
  } else {
    upperScore.value = Math.max(lowerScore.value, slider.valueAsNumber)
    slider.valueAsNumber = upperScore.value
  }
}

function setNearestScore(event: MouseEvent) {
  const track = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const fraction = Math.max(0, Math.min(1, (event.clientX - track.left) / track.width))
  const value = Math.round(fraction * 100) / 10
  if (value <= lowerScore.value || Math.abs(value - lowerScore.value) < Math.abs(value - upperScore.value)) {
    lowerScore.value = value
  } else {
    upperScore.value = value
  }
}

const scoreDistribution = computed(() => {
  const bins = Array.from({ length: 20 }, (_, index) => ({
    start: index / 2,
    end: (index + 1) / 2,
    count: 0,
  }))
  for (const { story } of categoryStories.value) {
    if (story.score != null && story.score >= 0 && story.score <= 10) {
      bins[Math.min(19, Math.floor(story.score * 2))]!.count++
    }
  }
  const peak = Math.max(0, ...bins.map(bin => bin.count))
  return { bins, peak }
})

function binLabel(bin: { start: number; end: number; count: number }) {
  const range = bin.end === 10 ? '到 10' : `到小于 ${bin.end}`
  return `${bin.start} ${range} 分，${bin.count} 条`
}
let request = 0
const format = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'long', timeZone: 'Asia/Shanghai' })
const date = (value: string) => format.format(new Date(value))
const timeFormat = new Intl.DateTimeFormat('zh-CN', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'Asia/Shanghai' })
const time = (value: string) => timeFormat.format(new Date(value))
const dateGroups = computed(() => {
  const groups = new Map<string, typeof visibleRows.value>()
  for (const entry of visibleRows.value) {
    const day = showingHeadlines.value && entry.story.published ? date(entry.story.published) : ''
    if (!groups.has(day)) groups.set(day, [])
    groups.get(day)!.push(entry)
  }
  return groups
})

async function get<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`请求失败（${response.status}）`)
  return response.json()
}

async function getHeadlinePage(value: Topic, last?: Story) {
  if (staticMode) {
    const snapshot = await getSnapshot()
    const matching = value === 'all' ? snapshot.headlines :
      snapshot.headlines.filter(story => (story.topic ?? 'other') === value)
    const start = last ? matching.findIndex(story => story.url === last.url && story.published === last.published) + 1 : 0
    return matching.slice(start, start + headlinePageSize + 1)
  }
  const params = new URLSearchParams({ limit: String(headlinePageSize + 1) })
  if (value !== 'all') params.set('topic', value)
  if (last?.published && last.url) {
    params.set('before_published', last.published)
    params.set('after_url', last.url)
  }
  return get<Story[]>(`/api/headlines?${params}`)
}

async function loadHeadlines(append = false) {
  if (append && headlinesLoading.value) return
  const current = ++headlineRequest
  const value = topic.value
  const last = append ? headlines.value.at(-1) : undefined
  if (!append) {
    headlines.value = []
    headlineTopic.value = null
    moreHeadlines.value = false
  }
  headlinesLoading.value = true
  headlinesError.value = false
  try {
    const page = await getHeadlinePage(value, last)
    if (current !== headlineRequest) return
    headlines.value.push(...page.slice(0, headlinePageSize))
    moreHeadlines.value = page.length > headlinePageSize
    headlineTopic.value = value
  } catch {
    if (current === headlineRequest) headlinesError.value = true
  } finally {
    if (current === headlineRequest) headlinesLoading.value = false
  }
}

async function openIssue(id: number) {
  const current = ++request
  selected.value = id
  error.value = ''
  if (id === 0) {
    loading.value = false
    if (headlineTopic.value !== topic.value) await loadHeadlines()
    return
  }
  loading.value = true
  try {
    const issue = staticMode ? (await getSnapshot()).issues.find(issue => issue.id === id) :
      await get<IssueDetail>(`/api/issues/${id}`)
    if (!issue) throw new Error('这期新闻不存在。')
    if (current === request) {
      active.value = issue
      if (!issue.model && order.value === 'latest') order.value = 'original'
    }
  } catch {
    if (current === request) error.value = '这期简报加载失败，请重新选择。'
  } finally {
    if (current === request) loading.value = false
  }
}

onMounted(async () => {
  try {
    const [media, archive] = await Promise.all([
      getHeadlinePage('all'),
      staticMode ? getSnapshot().then(snapshot => snapshot.issues) : get<Issue[]>('/api/issues'),
    ])
    hasHeadlines.value = media.length > 0
    headlines.value = media.slice(0, headlinePageSize)
    moreHeadlines.value = media.length > headlinePageSize
    issues.value = archive
    if (archive[0]) await openIssue(archive[0].id)
    else if (media.length) await openIssue(0)
    else loading.value = false
  } catch {
    error.value = staticMode ? '无法加载新闻快照，请刷新页面重试。' : '无法加载简报，请检查服务是否启动。'
    loading.value = false
  }
})
</script>

<template>
  <header class="masthead">
    <div class="shell">
      <h1>全球简报</h1>
      <div v-if="hasHeadlines && issues.length" class="view-picker" role="group" aria-label="阅读视图">
        <button type="button" :aria-pressed="!showingHeadlines"
          @click="openIssue(active?.id ?? issues[0]!.id)">评分新闻</button>
        <button type="button" :aria-pressed="showingHeadlines" @click="openIssue(0)">历史新闻</button>
      </div>
    </div>
  </header>
  <main class="shell">
    <div v-if="hasHeadlines || issues.length" class="toolbar">
      <div class="issue-title">
        <h2>{{ showingHeadlines ? '历史新闻' : '评分新闻' }}</h2>
        <p v-if="showingHeadlines" class="metadata">已显示 {{ stories.length }} 条 · 媒体 RSS · 按发布时间</p>
        <p v-else-if="active && !loading && !error" class="metadata">
          <time :datetime="active.published">{{ date(active.published) }}</time> · {{ visibleRows.length }} {{ active.model ? '个事件' : '条新闻' }}
          <template v-if="active.model"> · {{ stories.length }} 篇已评分</template>
        </p>
      </div>
      <label v-if="!showingHeadlines && issues.length" class="issue-picker">期次
        <select :value="selected" @change="openIssue(Number(($event.target as HTMLSelectElement).value))">
          <option v-for="issue in issues" :key="issue.id" :value="issue.id">{{ date(issue.published) }}</option>
        </select>
      </label>
    </div>
    <p v-if="loading" role="status">正在加载简报…</p>
    <p v-else-if="error" role="alert">{{ error }}</p>
    <template v-else-if="showingHeadlines || active">
      <div v-if="!showingHeadlines" class="score-panel">
        <button type="button" class="chart-toggle" :aria-expanded="mobileChartOpen" aria-controls="score-chart" @click="mobileChartOpen = !mobileChartOpen">
          <span>重要性 {{ lowerScore.toFixed(1) }}–{{ upperScore.toFixed(1) }} 分</span>
          <span>{{ mobileChartOpen ? '收起 ▴' : '筛选 ▾' }}</span>
        </button>
        <div id="score-chart" :class="{ expanded: mobileChartOpen }">
          <figure class="distribution" aria-labelledby="distribution-title">
            <figcaption class="distribution-caption">
              <h3 id="distribution-title">重要性分布</h3>
              <span>本期{{ topic === 'all' ? '全部' : topics[topic] }}报道 · {{ categoryStories.length }} 条</span>
            </figcaption>
            <div v-if="scoreDistribution.peak" class="distribution-plot">
              <div class="distribution-y" aria-hidden="true">
                <span>{{ scoreDistribution.peak }} 条</span>
                <span>0</span>
              </div>
              <div class="distribution-bars" aria-hidden="true">
                <div v-for="bin in scoreDistribution.bins" :key="bin.start" class="distribution-slot" :title="binLabel(bin)"
                  :class="{ 'outside-range': (bin.end <= lowerScore && bin.end !== 10) || bin.start > upperScore }">
                  <div v-if="bin.count" class="distribution-bar"
                    :style="{ height: (bin.count / scoreDistribution.peak * 100) + '%' }"></div>
                </div>
              </div>
              <div class="distribution-x" aria-hidden="true">
                <span v-for="mark in [0, 2, 4, 6, 8, 10]" :key="mark">{{ mark }}</span>
              </div>
              <ul class="sr-only">
                <li v-for="bin in scoreDistribution.bins.filter(item => item.count)" :key="bin.start">{{ binLabel(bin) }}</li>
              </ul>
            </div>
            <p v-else class="distribution-empty">当前分类暂无分数。</p>
          </figure>
          <div class="score-range" role="group" aria-label="重要性分数范围">
            <div class="range-track">
              <div class="range-rail" aria-hidden="true" @click="setNearestScore">
                <div class="range-fill" :style="{ left: (lowerScore * 10) + '%', right: ((10 - upperScore) * 10) + '%' }"></div>
                <span v-for="tick in 11" :key="tick" class="range-tick"
                  :class="{ 'in-range': tick - 1 >= lowerScore && tick - 1 <= upperScore }"
                  :style="{ left: ((tick - 1) * 10) + '%' }"></span>
              </div>
              <input class="range-input" type="range" min="0" max="10" step="0.1" :value="lowerScore" aria-label="最低分"
                @input="updateScore($event, 'lower')">
              <input class="range-input" type="range" min="0" max="10" step="0.1" :value="upperScore" aria-label="最高分"
                @input="updateScore($event, 'upper')">
            </div>
            <output class="range-values">筛选范围 {{ lowerScore.toFixed(1) }}–{{ upperScore.toFixed(1) }} 分</output>
          </div>
        </div>
      </div>
      <div class="topic-filters" role="group" aria-label="新闻分类">
        <button v-for="(label, value) in topics" :key="value" type="button"
          :aria-pressed="topic === value" @click="selectTopic(value)">{{ label }}</button>
      </div>
      <div v-if="!showingHeadlines" class="feed-controls" role="group" aria-label="新闻排序">
        <button type="button" :aria-pressed="order === 'original'" @click="order = 'original'">简报顺序</button>
        <button type="button" :aria-pressed="order === 'score'" @click="order = 'score'">重要性</button>
        <button type="button" :disabled="!hasCoverage" :aria-pressed="order === 'coverage' && hasCoverage"
          @click="order = 'coverage'">报道量</button>
        <button v-if="active?.model" type="button" :aria-pressed="order === 'latest'"
          @click="order = 'latest'">时间</button>
      </div>
      <p v-if="!stories.length && !(showingHeadlines && (headlinesLoading || headlinesError))" class="feed-empty" role="status">
        {{ showingHeadlines ? '当前分类暂无报道。' : '当前分类和分数范围内没有新闻。' }}
      </p>
      <section v-for="[day, entries] in dateGroups" :key="day">
        <h3 v-if="day" class="issue-divider">{{ day }}</h3>
        <ol :key="selected ?? 0" class="stories" :class="{ headlines: showingHeadlines, 'scored-stories': active?.model && !showingHeadlines }">
        <li v-for="{ story, index, reports } in entries" :key="story.event_id || index">
          <span v-if="story.score != null" class="score" :aria-label="'重要性 ' + story.score.toFixed(1)">{{ story.score.toFixed(1) }}</span>
          <div class="story">
            <h3>
              <a :href="story.url || active?.url || undefined" target="_blank" rel="noopener noreferrer"
                :lang="story.title_zh ? 'zh-CN' : story.language || 'en'">{{ story.title_zh || story.title }}</a>
            </h3>
            <div class="byline">
              <span>{{ story.source || '原简报' }}</span>
              <span v-if="!reports.length && !story.event_id && coverage(story)">另有 {{ coverage(story) }} 篇报道</span>
              <time v-if="story.published" class="mobile-time" :datetime="story.published">{{ time(story.published) }}</time>
            </div>
            <details v-if="story.why || story.summary" class="story-meta">
              <summary>{{ story.why ? '为什么值得看' : showingHeadlines ? '原文摘要' : '英文摘要' }}</summary>
              <p :lang="story.why ? 'zh-CN' : story.language || 'en'">{{ story.why || story.summary }}</p>
            </details>
            <details v-if="reports.length" class="story-meta">
              <summary>同事件报道（{{ reports.length }}）</summary>
              <ul class="related">
                <li v-for="report in reports" :key="report.url || report.title">
                  <a :href="report.url || undefined" target="_blank" rel="noopener noreferrer">
                    {{ report.title_zh || report.title }}
                  </a>
                  <span class="story-source">{{ report.source }} · {{ report.score?.toFixed(1) }} 分</span>
                  <p v-if="report.why">{{ report.why }}</p>
                </li>
              </ul>
            </details>
            <details v-else-if="story.related?.length" class="story-meta">
              <summary>其他报道（{{ story.related.length }}）</summary>
              <ul class="related">
                <li v-for="report in story.related" :key="report.url">
                  <a :href="report.url" target="_blank" rel="noopener noreferrer">{{ report.source }}</a>
                </li>
              </ul>
            </details>
          </div>
          <time v-if="story.published" class="article-time" :datetime="story.published">{{ time(story.published) }}</time>
        </li>
        </ol>
      </section>
      <div v-if="showingHeadlines && (moreHeadlines || headlinesLoading || headlinesError)" class="headline-pagination">
        <p v-if="headlinesError" role="alert">报道加载失败，请重试。</p>
        <button type="button" :disabled="headlinesLoading" @click="loadHeadlines(headlines.length > 0)">
          {{ headlinesLoading ? '加载中…' : headlinesError ? '重试' : '加载更多' }}
        </button>
      </div>
      <footer v-if="!showingHeadlines && active?.url"><a :href="active.url" target="_blank" rel="noopener noreferrer">阅读本期原简报 ↗</a></footer>
    </template>
    <p v-else>暂无简报。导入 RSS 后刷新此页。</p>
  </main>
</template>

<style>
:root {
  font-family: system-ui, "Microsoft YaHei", sans-serif;
  color: #243146;
  background: #fcfbf9;
  --muted: #606a77;
  --line: #dce0e4;
  --accent: #245faf;
}
* { box-sizing: border-box; }
body { margin: 0; }
a { color: inherit; }
a:hover { color: var(--accent); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.shell { width: min(100% - 2.5rem, 55rem); margin-inline: auto; }
.masthead { border-bottom: 1px solid var(--line); }
.masthead .shell, .toolbar { display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
.masthead .shell { min-height: 3.5rem; }
h1, h2, h3, p { margin: 0; }
h1 { font-size: 1.06rem; font-weight: 750; }
h2 { font-size: 1.5rem; line-height: 1.25; }
.metadata, .issue-picker, .story-meta, footer { font-size: .82rem; color: var(--muted); }
.story-meta a, footer a { text-underline-offset: .18em; }
main { padding-block: 1.65rem 2rem; }
.view-picker { display: flex; gap: .4rem; margin: 0; }
.view-picker button {
  padding: .42rem .75rem; border: 1px solid var(--line); border-radius: .3rem;
  background: transparent; color: var(--muted); font: inherit; font-size: .85rem; cursor: pointer;
}
.view-picker button[aria-pressed="true"] { border-color: #aac3df; background: #e8eff8; color: var(--accent); font-weight: 650; }
.toolbar { margin-bottom: 1.15rem; }
.metadata { margin-top: .32rem; }
.distribution { margin: 0; padding-block: .8rem .2rem; border-top: 1px solid var(--line); }
.distribution-caption { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: .25rem .7rem; }
.distribution-caption span, .distribution-empty { color: var(--muted); font-size: .82rem; }
.distribution-empty { margin-top: .8rem; }
.distribution-plot {
  display: grid; grid-template-columns: 2.35rem minmax(0, 1fr); gap: .25rem .35rem;
  margin-top: .75rem; color: var(--muted); font-size: .75rem;
}
.distribution-y { display: flex; flex-direction: column; justify-content: space-between; text-align: right; }
.distribution-bars {
  height: 4.2rem; display: grid; grid-template-columns: repeat(20, minmax(0, 1fr)); gap: 2px;
  border: 1px solid var(--line); border-right: 0;
  background: linear-gradient(to bottom, transparent calc(50% - .5px), var(--line) 50%, transparent calc(50% + .5px));
}
.distribution-slot { display: flex; height: 100%; align-items: end; }
.distribution-bar { width: 100%; background: #80a8d8; border-top: 2px solid var(--accent); }
.outside-range .distribution-bar { opacity: .3; }
.distribution-x { grid-column: 2; display: flex; justify-content: space-between; }
.sr-only { position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.score-range { margin: 0 .5rem .65rem 2.7rem; }
.range-track { position: relative; margin-right: -.5rem; height: 2rem; }
.range-rail { position: absolute; inset: 0; cursor: pointer; }
.range-rail::before, .range-fill {
  position: absolute; top: calc(50% - 2px); height: 4px; border-radius: 4px; pointer-events: none;
}
.range-rail::before { content: ""; inset-inline: 0; background: #c6d7ea; }
.range-fill { background: var(--accent); }
.range-tick {
  position: absolute; top: 50%; width: 6px; height: 6px; border-radius: 50%;
  background: #a1bcdc; transform: translate(-50%, -50%); pointer-events: none;
}
.range-tick.in-range { background: var(--accent); }
.range-input {
  position: absolute; inset: 0 -.55rem; width: calc(100% + 1.1rem); height: 100%;
  appearance: none; margin: 0; padding: 0; border: 0; background: transparent; pointer-events: none;
}
.range-input::-webkit-slider-thumb {
  appearance: none; width: 1.1rem; height: 1.1rem; border-radius: 50%; border: 2px solid #fcfbf9;
  background: var(--accent); cursor: ew-resize; pointer-events: auto;
}
.range-input::-moz-range-thumb {
  box-sizing: border-box; width: 1.1rem; height: 1.1rem; border-radius: 50%; border: 2px solid #fcfbf9;
  background: var(--accent); cursor: ew-resize; pointer-events: auto;
}
.range-input:focus-visible { z-index: 1; outline-offset: 0; }
.range-values { display: block; text-align: right; color: var(--muted); font-size: .78rem; font-variant-numeric: tabular-nums; }
.topic-filters { display: flex; gap: .65rem; overflow-x: auto; border-bottom: 1px solid var(--line); }
.topic-filters button {
  flex: none; white-space: nowrap; padding: .5rem .2rem; border: 0; border-bottom: 2px solid transparent;
  color: var(--muted); background: transparent; font: inherit; font-size: .83rem; cursor: pointer;
}
.topic-filters button:focus-visible { outline-offset: -2px; }
.topic-filters button[aria-pressed="true"] { border-bottom-color: var(--accent); color: var(--accent); font-weight: 650; }
.feed-empty { padding-block: 1rem; color: var(--muted); }
.headline-pagination { margin-top: 1rem; text-align: center; color: var(--muted); }
.headline-pagination button {
  padding: .55rem 1rem; border: 1px solid var(--line); border-radius: .3rem;
  background: transparent; color: var(--accent); font: inherit; cursor: pointer;
}
.headline-pagination button:disabled { opacity: .65; cursor: wait; }
.issue-picker { display: flex; align-items: center; gap: .5rem; }
select { padding: .4rem; color: inherit; background: #fff; border: 1px solid var(--line); border-radius: .2rem; font: inherit; }
.feed-controls { display: flex; justify-content: flex-start; gap: 1rem; margin-block: .25rem 0; }
.feed-controls button {
  margin-bottom: -1px; padding: .55rem .1rem; color: var(--muted); background: transparent;
  border: 0; border-bottom: 2px solid transparent; font: inherit; font-size: .85rem; cursor: pointer;
}
.feed-controls button[aria-pressed="true"] { color: var(--accent); border-bottom-color: var(--accent); font-weight: 650; }
.feed-controls button:disabled { opacity: .55; cursor: default; }
.issue-divider { display: flex; align-items: center; gap: .55rem; color: var(--muted); font-size: .8rem; }
.issue-divider::before { content: ""; flex: 1; border-top: 1px solid var(--line); }
.stories { list-style: none; padding: 0; margin: 0; }
.stories > li { padding-block: .95rem; border-top: 1px solid var(--line); display: grid; grid-template-columns: 2.4rem minmax(0, 1fr); gap: .55rem; }
.stories.headlines > li { grid-template-columns: minmax(0, 1fr) auto; }
.stories.scored-stories > li { grid-template-columns: 2.4rem minmax(0, 1fr) auto; }
.related { margin: .35rem 0 0; padding-left: 1.2rem; }
h3.issue-divider { margin-block: .85rem .15rem; font-weight: 400; }
.article-time { padding-top: .18rem; color: var(--muted); font-size: .78rem; font-variant-numeric: tabular-nums; }
.score {
  align-self: start; padding-top: .18rem; text-align: right;
  color: #5a6d85; font: .78rem/1.4 ui-monospace, Consolas, monospace;
}
h3 { font-size: 1rem; font-weight: 625; line-height: 1.42; overflow-wrap: anywhere; }
h3 a { text-decoration: none; }
h3 a:hover { text-decoration: underline; }
.story-source { margin-left: .35rem; color: var(--muted); font-size: .78rem; font-weight: 400; }
.story-meta { margin-top: .25rem; overflow-wrap: anywhere; }
.story-meta p { margin-top: .35rem; max-width: 64ch; line-height: 1.55; }
summary { cursor: pointer; width: fit-content; }
footer { margin-top: 1rem; }
.view-picker button { border: 0; border-radius: .25rem; }
.score-panel { padding-right: .6rem; }
.chart-toggle, .mobile-time { display: none; }
.story h3 { font-size: 1.125rem; font-weight: 600; line-height: 1.5; }
.byline { display: flex; flex-wrap: wrap; align-items: baseline; gap: .7rem; margin-top: .25rem; color: var(--muted); font-size: .8rem; }
.story-meta { display: inline-block; margin: .4rem .8rem 0 0; vertical-align: top; }
.story-meta[open] { display: block; }
.story-meta[open] > p, .story-meta[open] > ul { padding-block: .25rem; }
.score { text-align: left; padding-top: .4rem; }
.article-time { padding-top: .4rem; }
.score-range { margin-bottom: .25rem; }
.distribution-caption h3 { font-size: .9rem; }
@media (max-width: 640px) {
  .shell { width: calc(100% - 2rem); }
  main { padding-top: 1.1rem; }
  h2 { font-size: 1.35rem; }
  .toolbar { align-items: flex-start; flex-wrap: wrap; gap: .65rem; margin-bottom: .8rem; }
  .metadata { line-height: 1.6; }
  .score-panel { padding: 0; }
  .chart-toggle { display: flex; align-items: center; justify-content: space-between; width: 100%; padding: .7rem 0; border: 0; border-block: 1px solid var(--line); background: transparent; color: var(--accent); font: inherit; font-size: .85rem; cursor: pointer; }
  #score-chart { display: none; padding-right: .6rem; }
  #score-chart.expanded { display: block; }
  .distribution { border: 0; }
  .stories > li, .stories.scored-stories > li { grid-template-columns: 1.7rem minmax(0, 1fr); gap: .4rem; }
  .stories.headlines > li { grid-template-columns: minmax(0, 1fr); }
  .article-time { display: none; }
  .mobile-time { display: inline; font-variant-numeric: tabular-nums; }
  .story h3 { font-size: 1.05rem; }
}
</style>
