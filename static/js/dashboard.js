(() => {
  const startInput = document.getElementById('analytics-start');
  const endInput = document.getElementById('analytics-end');
  const filterButton = document.getElementById('analytics-filter');
  if (!startInput || !endInput) return;
  const today = new Date();
  const ninetyDaysAgo = new Date(today);
  ninetyDaysAgo.setDate(today.getDate() - 90);
  const iso = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
  startInput.value = iso(ninetyDaysAgo);
  endInput.value = iso(today);
  const charts = {};
  const currency = (value) => Number(value).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

  function drawChart(id, type, labels, datasets, extra = {}) {
    const canvas = document.getElementById(id);
    if (!canvas || !window.Chart) return;
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart(canvas, {
      type,
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: type === 'doughnut', position: 'bottom' } },
        scales: type === 'doughnut' ? {} : { y: { beginAtZero: true } },
        ...extra
      }
    });
  }

  async function loadAnalytics() {
    const params = new URLSearchParams({ start: startInput.value, end: endInput.value });
    try {
      const response = await fetch(`/admin/api/analytics?${params}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Não foi possível carregar os indicadores.');
      document.getElementById('kpi-revenue').textContent = currency(data.kpis.revenue);
      document.getElementById('kpi-orders').textContent = data.kpis.orders;
      document.getElementById('kpi-ticket').textContent = currency(data.kpis.average_ticket);
      drawChart('revenue-chart', 'bar', data.monthly.map((row) => row.month), [
        { label: 'Faturamento', data: data.monthly.map((row) => row.revenue), borderWidth: 1 }
      ]);
      drawChart('channel-chart', 'doughnut', data.channel.map((row) => row.source === 'SITE' ? 'Site' : 'Balcão / telefone'), [
        { label: 'Pedidos', data: data.channel.map((row) => row.orders) }
      ]);
      drawChart('flavor-chart', 'bar', data.flavors.map((row) => row.flavor_name), [
        { label: 'Unidades equivalentes', data: data.flavors.map((row) => row.sold), borderWidth: 1 }
      ], { indexAxis: 'y' });
      drawChart('employee-chart', 'bar', data.employees.map((row) => row.name), [
        { label: 'Pedidos registrados', data: data.employees.map((row) => row.orders), borderWidth: 1 }
      ], { indexAxis: 'y' });
      const table = document.getElementById('quarter-table');
      table.replaceChildren();
      if (!data.quarter.length) {
        const row = document.createElement('tr'); const cell = document.createElement('td');
        cell.colSpan = 3; cell.textContent = 'Sem dados no período selecionado.'; row.appendChild(cell); table.appendChild(row);
      } else {
        data.quarter.forEach((item) => {
          const row = document.createElement('tr');
          [item.quarter, item.orders, currency(item.revenue)].forEach((value) => {
            const cell = document.createElement('td'); cell.textContent = value; row.appendChild(cell);
          });
          table.appendChild(row);
        });
      }
    } catch (error) {
      window.showToast(error.message, 'error');
    }
  }
  filterButton?.addEventListener('click', loadAnalytics);
  loadAnalytics();
})();
