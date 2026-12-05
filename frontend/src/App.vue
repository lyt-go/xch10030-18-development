<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">文物修复保护档案系统</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">文物修复师、检测分析师和保护规划师共同管理可移动文物的检测评估、修复方案和预防性保护记录，核验修复效果后按年度汇总保护成果报告。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "跨模块仪表板", path: "/dashboard" }, { label: "文物登记", path: "/artifact_register" }, { label: "病害评估", path: "/damage_assess" }, { label: "材料分析", path: "/material_analysis" }, { label: "修复方案", path: "/restore_plan" }, { label: "修复实施", path: "/restore_process" }, { label: "修复验收", path: "/restore_accept" }, { label: "环境监控", path: "/env_monitor" }, { label: "虫霉防治", path: "/pest_control" }, { label: "展览筹划", path: "/exhibit_plan" }, { label: "外借管理", path: "/loan_out" }, { label: "运输记录", path: "/transport_record" }, { label: "保险管理", path: "/insurance_policy" }, { label: "馆际保证清单", path: "/guarantee_list" }, { label: "数字化项目", path: "/digitize_project" }, { label: "技艺培训", path: "/skill_training" }, { label: "学术成果", path: "/research_pub" }, { label: "年度报告", path: "/annual_report" }, { label: "设备校准", path: "/equipment_calib" }, { label: "标准管理", path: "/standard_reg" }]
</script>
