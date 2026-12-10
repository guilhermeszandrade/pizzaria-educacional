(() => {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';
  window.csrfToken = csrfToken;
  window.postJSON = async (url, data) => {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
      body: JSON.stringify(data)
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.message || 'Não foi possível concluir a solicitação.');
    return payload;
  };

  const toastRegion = document.getElementById('toast-region');
  window.showToast = (message, type = 'success') => {
    if (!toastRegion) return;
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    toastRegion.appendChild(toast);
    window.setTimeout(() => toast.remove(), 3500);
  };

  const menuToggle = document.querySelector('[data-menu-toggle]');
  const nav = document.querySelector('[data-main-nav]');
  menuToggle?.addEventListener('click', () => {
    const expanded = menuToggle.getAttribute('aria-expanded') === 'true';
    menuToggle.setAttribute('aria-expanded', String(!expanded));
    nav?.classList.toggle('is-open', !expanded);
  });

  document.querySelectorAll('[data-mask]').forEach((input) => {
    input.addEventListener('input', () => {
      const digits = input.value.replace(/\D/g, '');
      if (input.dataset.mask === 'cpf') {
        input.value = digits.slice(0, 11).replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d{1,2})$/, '$1-$2');
      } else if (input.dataset.mask === 'phone') {
        const value = digits.slice(0, 11);
        input.value = value.length <= 10
          ? value.replace(/(\d{2})(\d)/, '($1) $2').replace(/(\d{4})(\d)/, '$1-$2')
          : value.replace(/(\d{2})(\d)/, '($1) $2').replace(/(\d{5})(\d)/, '$1-$2');
      } else if (input.dataset.mask === 'cep') {
        input.value = digits.slice(0, 8).replace(/(\d{5})(\d)/, '$1-$2');
      }
    });
  });

  const password = document.getElementById('register-password');
  const passwordHint = document.getElementById('password-hint');
  password?.addEventListener('input', () => {
    const value = password.value;
    const valid = value.length >= 10 && /[a-z]/.test(value) && /[A-Z]/.test(value) && /\d/.test(value) && /[^A-Za-z0-9]/.test(value);
    passwordHint.textContent = valid ? 'Senha forte ✓' : 'Use 10+ caracteres, maiúscula, minúscula, número e símbolo.';
    passwordHint.classList.toggle('valid-hint', valid);
  });

  const registerForm = document.getElementById('register-form');
  function isValidCpf(raw) {
    const cpf = raw.replace(/\D/g, '');
    if (cpf.length !== 11 || /^(\d)\1{10}$/.test(cpf)) return false;
    for (let length = 9; length <= 10; length += 1) {
      let sum = 0;
      for (let i = 0; i < length; i += 1) sum += Number(cpf[i]) * (length + 1 - i);
      let digit = (sum * 10) % 11;
      if (digit === 10) digit = 0;
      if (digit !== Number(cpf[length])) return false;
    }
    return true;
  }
  registerForm?.addEventListener('submit', (event) => {
    const cpf = registerForm.querySelector('[name="cpf"]');
    const phone = registerForm.querySelector('[name="phone"]');
    const pass = registerForm.querySelector('[name="password"]');
    const confirm = registerForm.querySelector('[name="confirm_password"]');
    if (!isValidCpf(cpf.value) || ![10, 11].includes(phone.value.replace(/\D/g, '').length) || pass.value !== confirm.value) {
      event.preventDefault();
      window.showToast('Confira CPF, telefone e confirmação da senha.', 'error');
    }
  });

  const sidebarToggle = document.querySelector('[data-sidebar-toggle]');
  sidebarToggle?.addEventListener('click', () => {
    document.querySelector('.workspace-shell')?.classList.toggle('sidebar-open');
  });

  const productType = document.getElementById('product-type');
  const pizzaPriceFields = document.getElementById('pizza-price-fields');
  const togglePizzaPrices = () => { if (pizzaPriceFields && productType) pizzaPriceFields.hidden = productType.value !== 'PIZZA'; };
  productType?.addEventListener('change', togglePizzaPrices);
  togglePizzaPrices();

  document.querySelectorAll('.flash').forEach((flash) => {
    window.setTimeout(() => flash.classList.add('fade-out'), 4500);
  });

  const drawer = document.getElementById('cart-drawer');
  const drawerItems = document.getElementById('drawer-items');
  const drawerSubtotal = document.getElementById('drawer-subtotal');
  const formatMoney = (value) => `R$ ${Number(value).toFixed(2).replace('.', ',')}`;
  async function openCartDrawer() {
    if (!drawer) return;
    drawer.hidden = false;
    document.body.classList.add('modal-open');
    drawerItems.replaceChildren();
    const loading = document.createElement('p'); loading.className = 'muted'; loading.textContent = 'Carregando itens...'; drawerItems.appendChild(loading);
    try {
      const response = await fetch('/api/carrinho');
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || 'Não foi possível carregar o carrinho.');
      drawerItems.replaceChildren();
      if (!data.items.length) {
        const empty = document.createElement('div'); empty.className = 'drawer-empty';
        const icon = document.createElement('span'); icon.textContent = '🛒';
        const message = document.createElement('p'); message.textContent = 'Seu carrinho está vazio.';
        empty.append(icon, message); drawerItems.appendChild(empty);
      } else {
        data.items.forEach((item) => {
          const row = document.createElement('div'); row.className = 'drawer-item';
          const title = document.createElement('strong'); title.textContent = `${item.quantity}× ${item.name}`;
          const price = document.createElement('span'); price.textContent = formatMoney(item.total);
          row.append(title, price); drawerItems.appendChild(row);
        });
      }
      drawerSubtotal.textContent = formatMoney(data.subtotal);
    } catch (error) {
      drawerItems.replaceChildren(); const message = document.createElement('p'); message.className = 'error-text'; message.textContent = error.message; drawerItems.appendChild(message);
    }
  }
  document.querySelectorAll('[data-cart-drawer-open]').forEach((button) => button.addEventListener('click', openCartDrawer));
  document.querySelectorAll('[data-cart-drawer-close]').forEach((button) => button.addEventListener('click', () => { drawer.hidden = true; document.body.classList.remove('modal-open'); }));
  drawer?.addEventListener('click', (event) => { if (event.target === drawer) { drawer.hidden = true; document.body.classList.remove('modal-open'); } });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && drawer && !drawer.hidden) { drawer.hidden = true; document.body.classList.remove('modal-open'); } });

  const removeButtons = document.querySelectorAll('[data-cart-remove]');
  removeButtons.forEach((button) => button.addEventListener('click', async () => {
    try {
      await window.postJSON('/api/carrinho/remover', { index: Number(button.dataset.cartRemove) });
      window.location.reload();
    } catch (error) { window.showToast(error.message, 'error'); }
  }));
})();
