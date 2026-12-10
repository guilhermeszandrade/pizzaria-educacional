(() => {
  const grid = document.getElementById('orders-grid');
  if (!grid) return;
  const updated = document.getElementById('queue-updated');
  const initialIds = [...grid.querySelectorAll('[data-order-id]')].map((card) => card.dataset.orderId).sort().join(',');
  const labels = { RECEIVED: 'Recebido', PREPARING: 'Em preparo', OUT_FOR_DELIVERY: 'Saiu para entrega' };

  async function refreshQueue() {
    try {
      const response = await fetch('/operacao/api/fila', { headers: { 'Accept': 'application/json' } });
      if (!response.ok) return;
      const data = await response.json();
      const currentIds = data.orders.map((order) => String(order.id)).sort().join(',');
      // Para simplificar o ensino e evitar inserir HTML vindo do banco sem sanitização,
      // recarregamos a página quando o conjunto muda e só atualizamos badges existentes.
      if (currentIds !== initialIds) { window.location.reload(); return; }
      data.orders.forEach((order) => {
        const card = grid.querySelector(`[data-order-id="${order.id}"]`);
        const badge = card?.querySelector('.status-badge');
        if (badge) {
          badge.textContent = labels[order.status] || order.status;
          badge.className = `status-badge status-${String(order.status).toLowerCase()}`;
        }
      });
      if (updated) updated.textContent = new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    } catch (error) {
      console.warn('Falha ao atualizar a fila:', error);
    }
  }
  window.setInterval(refreshQueue, 15000);
})();
