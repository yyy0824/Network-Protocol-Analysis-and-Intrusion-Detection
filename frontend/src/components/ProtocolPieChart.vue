<template>
  <v-chart :option="option" style="height:280px" autoresize />
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { PieChart } from 'echarts/charts'
import { TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { getProtocolDistribution } from '../utils/api.js'

use([PieChart, TooltipComponent, LegendComponent, CanvasRenderer])

const props = defineProps({ dataset: { type: String, default: null } })

const option = ref({})

async function load() {
  try {
    const data = await getProtocolDistribution(props.dataset)
    const items = Array.isArray(data)
      ? data.map(d => ({ name: d.name, value: d.count }))
      : Object.entries(data).map(([name, value]) => ({ name, value }))
    option.value = {
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { orient: 'vertical', right: 10, top: 'center', textStyle: { fontSize: 12 } },
      color: ['#1677ff', '#52c41a', '#faad14', '#ff4d4f', '#722ed1'],
      series: [{
        type: 'pie',
        radius: ['40%', '70%'],
        center: ['40%', '50%'],
        data: items,
        label: { show: false },
        emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' } },
      }],
    }
  } catch {}
}

function reload() { load() }
defineExpose({ reload })

watch(() => props.dataset, load)
onMounted(load)
</script>
