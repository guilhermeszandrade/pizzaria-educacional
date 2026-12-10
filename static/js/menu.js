(() => {
  const cards = [...document.querySelectorAll('.product-card')];
  const tabs = [...document.querySelectorAll('[data-filter]')];
  const search = document.getElementById('menu-search');
  const empty = document.getElementById('menu-empty');
  let activeCategory = 'all';

  function filterCards() {
    const term = (search?.value || '').trim().toLocaleLowerCase('pt-BR');
    let visible = 0;
    cards.forEach((card) => {
      const categoryMatches = activeCategory === 'all' || card.dataset.category === activeCategory;
      const searchMatches = card.dataset.name.includes(term);
      card.hidden = !(categoryMatches && searchMatches);
      if (!card.hidden) visible += 1;
    });
    if (empty) empty.hidden = visible > 0;
  }
  tabs.forEach((tab) => tab.addEventListener('click', () => {
    activeCategory = tab.dataset.filter;
    tabs.forEach((item) => item.classList.toggle('active', item === tab));
    filterCards();
  }));
  search?.addEventListener('input', filterCards);

  const modal = document.getElementById('pizza-modal');
  const productId = document.getElementById('pizza-product-id');
  const title = document.getElementById('pizza-modal-title');
  const size = document.getElementById('pizza-size');
  const firstFlavor = document.getElementById('pizza-flavor-one');
  const secondFlavor = document.getElementById('pizza-flavor-two');
  const crust = document.getElementById('pizza-crust');
  const price = document.getElementById('pizza-price');
  let lastPrice = null;

  const getPrice = async () => {
    if (!size.value || !firstFlavor.value) { price.textContent = 'Selecione o tamanho'; lastPrice = null; return; }
    if (secondFlavor.value && secondFlavor.value === firstFlavor.value) {
      price.textContent = 'Escolha sabores diferentes'; lastPrice = null; return;
    }
    const params = new URLSearchParams({ tamanho: size.value, sabor: firstFlavor.value, borda: crust.value });
    if (secondFlavor.value) params.append('sabor', secondFlavor.value);
    try {
      const response = await fetch(`/api/precos-pizza?${params.toString()}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Não foi possível calcular o preço.');
      lastPrice = data.price;
      price.textContent = `R$ ${data.price.toFixed(2).replace('.', ',')}`;
    } catch (error) {
      lastPrice = null;
      price.textContent = error.message;
    }
  };

  document.querySelectorAll('[data-pizza-open]').forEach((button) => button.addEventListener('click', () => {
    productId.value = button.dataset.pizzaOpen;
    title.textContent = `Personalize: ${button.dataset.productName}`;
    firstFlavor.value = button.dataset.pizzaOpen;
    secondFlavor.value = '';
    size.value = '';
    modal.hidden = false;
    document.body.classList.add('modal-open');
    getPrice();
  }));
  document.querySelectorAll('[data-modal-close]').forEach((button) => button.addEventListener('click', () => {
    modal.hidden = true;
    document.body.classList.remove('modal-open');
  }));
  modal?.addEventListener('click', (event) => {
    if (event.target === modal) { modal.hidden = true; document.body.classList.remove('modal-open'); }
  });
  [size, firstFlavor, secondFlavor, crust].forEach((field) => field?.addEventListener('change', getPrice));

  document.getElementById('pizza-form')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!size.value || !firstFlavor.value || lastPrice === null) {
      window.showToast('Selecione tamanho e sabor válidos.', 'error');
      return;
    }
    try {
      const data = await window.postJSON('/api/carrinho/adicionar', {
        product_id: Number(firstFlavor.value),
        second_product_id: secondFlavor.value ? Number(secondFlavor.value) : null,
        size_id: Number(size.value),
        crust_id: crust.value ? Number(crust.value) : null,
        quantity: 1
      });
      window.showToast(data.message);
      modal.hidden = true;
      document.body.classList.remove('modal-open');
      document.querySelectorAll('.cart-count').forEach((node) => node.textContent = data.cart_count);
    } catch (error) { window.showToast(error.message, 'error'); }
  });

  document.querySelectorAll('[data-add-simple]').forEach((button) => button.addEventListener('click', async () => {
    try {
      const data = await window.postJSON('/api/carrinho/adicionar', { product_id: Number(button.dataset.addSimple), quantity: 1 });
      window.showToast(data.message);
      document.querySelectorAll('.cart-count').forEach((node) => node.textContent = data.cart_count);
    } catch (error) { window.showToast(error.message, 'error'); }
  }));
})();
