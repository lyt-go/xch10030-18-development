<template>
  <section class="page" data-module="restore-dashboard">
    <header class="page-head">
      <div>
        <h2>跨模块修复保护仪表板</h2>
        <p class="page-desc">通过5条跨模块数据链路查看文物修复保护全貌</p>
      </div>
    </header>

    <!-- 系统概览 -->
    <div v-if="healthState === 'error'" role="alert" class="error-text">系统健康面板加载失败。 <button class="btn" @click="loadAll">重试</button></div>
    <div v-if="healthState === 'loading'" role="status">正在加载跨模块数据…</div>

    <template v-if="healthState === 'ready'">
      <div class="stat-row">
        <article class="stat-card">
          <span class="stat-label">业务模块</span>
          <strong class="stat-value">{{ health?.summary?.total_modules ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">记录总量</span>
          <strong class="stat-value">{{ health?.summary?.total_records ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">待处理</span>
          <strong class="stat-value" style="color:#d97706">{{ health?.summary?.total_pending ?? 0 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">异常记录</span>
          <strong class="stat-value" style="color:#dc2626">{{ health?.summary?.total_abnormal ?? 0 }}</strong>
        </article>
      </div>

      <!-- 修复管线全景 -->
      <section style="margin-bottom: 24px;">
        <h3>修复管线全景</h3>
        <div class="stat-row">
          <article class="stat-card" v-for="item in pipelineCards" :key="item.label">
            <span class="stat-label">{{ item.label }}</span>
            <strong class="stat-value">{{ item.value }}</strong>
          </article>
        </div>
      </section>

      <!-- 双栏布局 -->
      <div class="dashboard-grid">
        <!-- 主修复链路 -->
        <div class="dash-section">
          <h3>主修复链路</h3>
          <div v-if="chainState === 'loading'" role="status">加载中…</div>
          <div v-else-if="chainState === 'error'" role="alert" class="error-text">加载失败</div>
          <div v-else class="chain-list">
            <div v-for="chain in (restoreChains?.chains ?? [])" :key="chain.artifact?.id ?? ''" class="chain-card">
              <div class="chain-artifact">
                <strong>{{ chain.artifact?.['藏品编号'] ?? '?' }}</strong>
                <span class="chain-name">{{ chain.artifact?.['藏品名称'] ?? '' }}</span>
                <span :class="['chain-stage-badge', `stage-${chain.summary?.stage_count ?? 0}`]">
                  {{ chain.summary?.stage_count ?? 0 }}/5 阶段
                </span>
              </div>
              <div class="chain-stages">
                <span :class="['stage-dot', chain.summary?.has_damage ? 'done' : 'empty']" title="病害评估"></span>
                <span class="stage-line"></span>
                <span :class="['stage-dot', chain.summary?.has_analysis ? 'done' : 'empty']" title="材料分析"></span>
                <span class="stage-line"></span>
                <span :class="['stage-dot', chain.summary?.has_plan ? 'done' : 'empty']" title="修复方案"></span>
                <span class="stage-line"></span>
                <span :class="['stage-dot', chain.summary?.has_process ? 'done' : 'empty']" title="修复实施"></span>
                <span class="stage-line"></span>
                <span :class="['stage-dot', chain.summary?.has_accept ? 'done' : 'empty']" title="修复验收"></span>
              </div>
            </div>
            <p v-if="(restoreChains?.chains ?? []).length === 0" class="empty-state">暂无主修复链路数据</p>
          </div>
        </div>

        <!-- 预防性保护 -->
        <div class="dash-section">
          <h3>预防性保护预警</h3>
          <div v-if="preventiveState === 'loading'" role="status">加载中…</div>
          <div v-else>
            <div class="stat-row">
              <article class="stat-card" style="flex:1">
                <span class="stat-label">环境记录</span>
                <strong class="stat-value">{{ prevSummary?.env_total ?? 0 }}</strong>
              </article>
              <article class="stat-card" style="flex:1">
                <span class="stat-label">虫霉记录</span>
                <strong class="stat-value">{{ prevSummary?.pest_total ?? 0 }}</strong>
              </article>
              <article class="stat-card" style="flex:1">
                <span class="stat-label">预警</span>
                <strong class="stat-value" :style="{color: (prevSummary?.alert_count ?? 0) > 0 ? '#dc2626' : '#22c55e'}">{{ prevSummary?.alert_count ?? 0 }}</strong>
              </article>
            </div>
            <div v-if="(preventiveData?.alerts ?? []).length > 0" class="alert-list">
              <div v-for="alert in (preventiveData?.alerts ?? [])" :key="alert.type" class="alert-item">
                <strong :class="alert.type === '环境超标' ? 'text-warning' : 'text-danger'">{{ alert.type }}</strong>
                <span>{{ alert.count }}处：{{ (alert.regions ?? []).join('、') }}</span>
                <p class="alert-advice">{{ alert.advice }}</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="dashboard-grid">
        <!-- 展览管理链路 -->
        <div class="dash-section">
          <h3>展览管理链路</h3>
          <div v-if="exhibitState === 'loading'" role="status">加载中…</div>
          <div v-else>
            <div v-for="chain in (exhibitChains?.chains ?? []).slice(0, 3)" :key="chain.exhibit?.id ?? ''" class="chain-card">
              <strong>{{ chain.exhibit?.['展览名称'] ?? '' }}</strong>
              <span class="muted" style="font-size:12px">状态: {{ chain.exhibit?.status ?? '' }}</span>
              <div class="exhibit-details">
                <span class="tag">外借: {{ chain.summary?.loan_count ?? 0 }}</span>
                <span class="tag">运输: {{ chain.summary?.transport_count ?? 0 }}</span>
                <span class="tag">保险: {{ chain.summary?.insurance_count ?? 0 }}</span>
              </div>
            </div>
            <p v-if="(exhibitChains?.chains ?? []).length === 0" class="empty-state">暂无展览链路数据</p>
          </div>
        </div>

        <!-- 数字化研究链路 -->
        <div class="dash-section">
          <h3>数字化研究链路</h3>
          <div v-if="digiState === 'loading'" role="status">加载中…</div>
          <div v-else>
            <div class="stat-row" style="margin-bottom: 12px">
              <article class="stat-card" style="flex:1">
                <span class="stat-label">数字化项目</span>
                <strong class="stat-value">{{ digiResearch?.digitize_count ?? 0 }}</strong>
              </article>
              <article class="stat-card" style="flex:1">
                <span class="stat-label">学术成果</span>
                <strong class="stat-value">{{ digiResearch?.research_count ?? 0 }}</strong>
              </article>
            </div>
            <div v-for="chain in (digiResearch?.chains ?? []).slice(0, 5)" :key="chain.digitize?.id ?? ''" class="chain-card" style="font-size:13px">
              <span>采集: {{ chain.digitize?.['采集方式'] ?? '' }} ({{ chain.digitize?.status ?? '' }})</span>
              <span v-if="chain.has_research" class="tag" style="float:right">有学术成果</span>
              <span v-else class="tag muted-tag" style="float:right">无成果</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 综合管理链路 -->
      <section>
        <h3>综合管理看板</h3>
        <div v-if="mgmtState === 'loading'" role="status">加载中…</div>
        <div v-else class="mgmt-grid">
          <div class="chain-card">
            <h4>技艺培训</h4>
            <p>总计 {{ mgmtData?.skill_training?.total ?? 0 }} | 通过 {{ mgmtData?.skill_training?.passed ?? 0 }} | 需补训 {{ mgmtData?.skill_training?.need_retrain ?? 0 }}</p>
            <div v-for="t in (mgmtData?.skill_training?.recent ?? [])" :key="t.id" class="tiny-row"><span>{{ t['培训主题'] }}</span><small class="muted">{{ t['培训日期'] }}</small></div>
          </div>
          <div class="chain-card">
            <h4>设备校准</h4>
            <p>总计 {{ mgmtData?.equipment_calib?.total ?? 0 }} | 合格 {{ mgmtData?.equipment_calib?.qualified ?? 0 }} | 不合格 {{ mgmtData?.equipment_calib?.unqualified ?? 0 }}</p>
            <div v-for="e in (mgmtData?.equipment_calib?.recent ?? [])" :key="e.id" class="tiny-row"><span>{{ e['设备名称'] }}</span><small class="muted">{{ e['校准结果'] }}</small></div>
          </div>
          <div class="chain-card">
            <h4>标准管理</h4>
            <p>总计 {{ mgmtData?.standard_reg?.total ?? 0 }} | 现行 {{ mgmtData?.standard_reg?.current ?? 0 }} | 即将实施 {{ mgmtData?.standard_reg?.upcoming ?? 0 }}</p>
          </div>
          <div class="chain-card">
            <h4>年度报告</h4>
            <p>总计 {{ mgmtData?.annual_report?.total ?? 0 }} | 已发布 {{ mgmtData?.annual_report?.published ?? 0 }}</p>
            <div v-for="r in (mgmtData?.annual_report?.recent ?? [])" :key="r.id" class="tiny-row"><span>{{ r['报告年份'] }}</span><small class="muted">{{ r['取得成果'] }}</small></div>
          </div>
        </div>
      </section>
    </template>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchJson } from '@/api/client'

interface SimpleDict { [key: string]: any }

const health = ref<SimpleDict | null>(null)
const healthState = ref<'loading' | 'ready' | 'error'>('loading')

const pipeline = ref<SimpleDict | null>(null)
const restoreChains = ref<SimpleDict | null>(null)
const chainState = ref<'loading' | 'ready' | 'error'>('loading')

const preventiveData = ref<SimpleDict | null>(null)
const prevSummary = ref<SimpleDict | null>(null)
const preventiveState = ref<'loading' | 'ready' | 'error'>('loading')

const exhibitChains = ref<SimpleDict | null>(null)
const exhibitState = ref<'loading' | 'ready' | 'error'>('loading')

const digiResearch = ref<SimpleDict | null>(null)
const digiState = ref<'loading' | 'ready' | 'error'>('loading')

const mgmtData = ref<SimpleDict | null>(null)
const mgmtState = ref<'loading' | 'ready' | 'error'>('loading')

const pipelineCards = ref<{ label: string; value: number }[]>([])

Promise.all([
  fetchJson<SimpleDict>('/api/cross/health'),
  fetchJson<SimpleDict>('/api/cross/restore-pipeline'),
  fetchJson<SimpleDict>('/api/cross/restore-chain'),
  fetchJson<SimpleDict>('/api/cross/preventive'),
  fetchJson<SimpleDict>('/api/cross/exhibition'),
  fetchJson<SimpleDict>('/api/cross/digitize-research'),
  fetchJson<SimpleDict>('/api/cross/management'),
]).then(([h, pl, rc, pr, ex, dr, mg]) => {
  // health
  try { health.value = h; healthState.value = 'ready' } catch { healthState.value = 'error' }

  // restore pipeline
  try {
    pipeline.value = pl
    const p = pl as SimpleDict
    const cards: { label: string; value: number }[] = [
      { label: '登记文物', value: (p['artifact_register'] as number) ?? 0 },
      { label: '修复中', value: (p['artifact_repairing'] as number) ?? 0 },
      { label: '病害评估', value: (p['damage_assess'] as number) ?? 0 },
      { label: '已评估', value: (p['damage_done'] as number) ?? 0 },
      { label: '材料分析', value: (p['material_analysis'] as number) ?? 0 },
      { label: '修复方案', value: (p['restore_plan'] as number) ?? 0 },
      { label: '方案执行中', value: (p['plan_running'] as number) ?? 0 },
      { label: '验收通过', value: (p['accept_pass'] as number) ?? 0 },
      { label: '需整改', value: (p['accept_fix'] as number) ?? 0 },
    ]
    pipelineCards.value = cards
  } catch { /* ignore */ }

  // restore chain
  try { restoreChains.value = rc; chainState.value = 'ready' } catch { chainState.value = 'error' }

  // preventive
  try {
    preventiveData.value = pr
    const pp = pr as SimpleDict
    prevSummary.value = (pp['summary'] as SimpleDict) ?? {}
    preventiveState.value = 'ready'
  } catch { preventiveState.value = 'error' }

  // exhibition
  try { exhibitChains.value = ex; exhibitState.value = 'ready' } catch { exhibitState.value = 'error' }

  // digitize-research
  try { digiResearch.value = dr; digiState.value = 'ready' } catch { digiState.value = 'error' }

  // management
  try { mgmtData.value = mg; mgmtState.value = 'ready' } catch { mgmtState.value = 'error' }
}).catch(() => {
  healthState.value = 'error'
  chainState.value = 'error'
  preventiveState.value = 'error'
  exhibitState.value = 'error'
  digiState.value = 'error'
  mgmtState.value = 'error'
})

async function loadAll() {
  healthState.value = 'loading'
  chainState.value = 'loading'
  preventiveState.value = 'loading'
  exhibitState.value = 'loading'
  digiState.value = 'loading'
  mgmtState.value = 'loading'
  window.location.reload()
}
onMounted(() => { /* already loaded via Promise.all */ })
</script>

<style scoped>
.dashboard-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 24px;
}
@media (max-width: 900px) {
  .dashboard-grid { grid-template-columns: 1fr; }
}
.dash-section {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
}
.dash-section h3 { margin: 0 0 12px; font-size: 16px; }
.chain-list { max-height: 360px; overflow-y: auto; }
.chain-card {
  padding: 10px 12px;
  border-bottom: 1px solid #f0f2f5;
}
.chain-artifact { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.chain-name { color: var(--muted); font-size: 13px; }
.chain-stage-badge {
  margin-left: auto;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: #f0f2f5;
}
.stage-0 { background: #fee2e2; color: #dc2626; }
.stage-1, .stage-2 { background: #fef3c7; color: #d97706; }
.stage-3, .stage-4 { background: #dbeafe; color: #2563eb; }
.stage-5 { background: #dcfce7; color: #16a34a; }
.chain-stages { display: flex; align-items: center; gap: 4px; }
.stage-dot { width: 12px; height: 12px; border-radius: 50%; }
.stage-dot.done { background: #22c55e; }
.stage-dot.empty { background: #e5e7eb; }
.stage-line { flex: 1; height: 2px; background: #e5e7eb; min-width: 8px; }
.alert-list { margin-top: 12px; }
.alert-item {
  padding: 10px 12px;
  border-radius: 8px;
  margin-bottom: 8px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  font-size: 13px;
}
.alert-advice { margin: 4px 0 0; font-size: 12px; color: var(--muted); }
.text-warning { color: #d97706; }
.text-danger { color: #dc2626; }
.tag {
  display: inline-block;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: #dbeafe;
  color: #2563eb;
  margin-left: 4px;
}
.muted-tag { background: #f0f2f5; color: #94a3b8; }
.exhibit-details { margin-top: 6px; }
.muted { color: var(--muted); }
.mgmt-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 16px;
}
.mgmt-grid .chain-card {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
}
.mgmt-grid .chain-card h4 {
  margin: 0 0 6px;
  font-size: 15px;
}
.tiny-row {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  padding: 3px 0;
}
</style>