<script>
  import { onMount, onDestroy } from 'svelte';
  import * as echarts from 'echarts';

  let {
    option = {},
    height = 200,
    theme = 'dark'
  } = $props();

  let chartContainer = $state(null);
  let chartInstance = null;
  let resizeObserver = null;

  onMount(() => {
    if (!chartContainer) return;

    chartInstance = echarts.init(chartContainer, theme, {
      renderer: 'canvas'
    });

    if (option) {
      chartInstance.setOption({
        backgroundColor: 'transparent',
        ...option
      });
    }

    resizeObserver = new ResizeObserver(() => {
      if (chartInstance) {
        chartInstance.resize();
      }
    });
    resizeObserver.observe(chartContainer);
  });

  onDestroy(() => {
    if (resizeObserver) resizeObserver.disconnect();
    if (chartInstance) {
      chartInstance.dispose();
      chartInstance = null;
    }
  });

  $effect(() => {
    if (chartInstance && option) {
      chartInstance.setOption({
        backgroundColor: 'transparent',
        ...option
      }, false, true);
    }
  });
</script>

<div 
  bind:this={chartContainer} 
  class="w-full" 
  style="height: {height}px;"
></div>
