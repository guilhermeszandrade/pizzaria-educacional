(() => {
  const form = document.getElementById('checkout-form');
  if (!form) return;
  const deliveryFields = document.getElementById('delivery-fields');
  const savedAddress = document.getElementById('saved-address');
  const newAddress = document.getElementById('new-address-fields');
  const feedback = document.getElementById('shipping-feedback');
  const shippingLabel = document.getElementById('checkout-shipping');
  const subtotal = Number(document.getElementById('checkout-subtotal')?.dataset.value || 0);
  const discountLabel = document.getElementById('checkout-discount');
  const totalLabel = document.getElementById('checkout-total');
  const couponFeedback = document.getElementById('coupon-feedback');
  let shipping = null;
  let discount = 0;
  let currentTotal = subtotal;
  const cashChangeInput = document.getElementById('cash-change');
  const cashChangeFeedback = document.getElementById('cash-change-feedback');

  const money = (value) => `R$ ${Number(value).toFixed(2).replace('.', ',')}`;
  const updateTotal = () => {
    const delivery = shipping ?? 0;
    currentTotal = Math.max(0, subtotal + delivery - discount);
    totalLabel.textContent = money(currentTotal);
    updateCashChange();
    discountLabel.textContent = money(discount);
  };
  const selectedOrderType = () => form.querySelector('[name="order_type"]:checked')?.value || 'DELIVERY';

  const quote = async (neighborhood, city) => {
    if (!neighborhood || !city) return;
    try {
      const params = new URLSearchParams({ bairro: neighborhood, cidade: city });
      const response = await fetch(`/api/frete?${params}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || 'Bairro fora da área de entrega.');
      shipping = data.fee;
      shippingLabel.textContent = money(shipping);
      feedback.textContent = `Entrega disponível para ${data.neighborhood}: ${money(shipping)}.`;
      feedback.classList.remove('error-text');
      updateTotal();
    } catch (error) {
      shipping = null;
      shippingLabel.textContent = 'Indisponível';
      feedback.textContent = error.message;
      feedback.classList.add('error-text');
      updateTotal();
    }
  };

  const enableNewAddress = (enabled) => {
    newAddress.hidden = !enabled;
    newAddress.querySelectorAll('input').forEach((input) => {
      input.required = enabled && ['checkout-cep', 'checkout-street', 'checkout-number', 'checkout-neighborhood', 'checkout-city', 'checkout-state'].includes(input.id);
    });
  };
  const updateDelivery = () => {
    const isDelivery = selectedOrderType() === 'DELIVERY';
    deliveryFields.hidden = !isDelivery;
    if (!isDelivery) {
      shipping = 0;
      shippingLabel.textContent = money(0);
      feedback.textContent = 'Retirada no balcão: sem taxa de entrega.';
      updateTotal();
      return;
    }
    shipping = null;
    shippingLabel.textContent = 'A calcular';
    const option = savedAddress?.selectedOptions[0];
    if (option?.value) {
      enableNewAddress(false);
      quote(option.dataset.neighborhood, option.dataset.city);
    } else {
      enableNewAddress(true);
      const neighborhood = document.getElementById('checkout-neighborhood').value;
      const city = document.getElementById('checkout-city').value;
      if (neighborhood && city) quote(neighborhood, city);
    }
    updateTotal();
  };
  form.querySelectorAll('[name="order_type"]').forEach((radio) => radio.addEventListener('change', updateDelivery));
  savedAddress?.addEventListener('change', updateDelivery);
  updateDelivery();

  document.getElementById('checkout-cep')?.addEventListener('blur', async (event) => {
    const cep = event.target.value.replace(/\D/g, '');
    if (cep.length !== 8) return;
    feedback.textContent = 'Consultando CEP...';
    try {
      const response = await fetch(`https://viacep.com.br/ws/${cep}/json/`);
      if (!response.ok) throw new Error('Serviço de CEP indisponível.');
      const data = await response.json();
      if (data.erro) throw new Error('CEP não encontrado.');
      document.getElementById('checkout-street').value = data.logradouro || '';
      document.getElementById('checkout-neighborhood').value = data.bairro || '';
      document.getElementById('checkout-city').value = data.localidade || '';
      document.getElementById('checkout-state').value = data.uf || '';
      await quote(data.bairro, data.localidade);
    } catch (error) {
      feedback.textContent = error.message;
      feedback.classList.add('error-text');
    }
  });
  ['checkout-neighborhood', 'checkout-city'].forEach((id) => document.getElementById(id)?.addEventListener('blur', () => {
    quote(document.getElementById('checkout-neighborhood').value, document.getElementById('checkout-city').value);
  }));

  const paymentPanels = {
    PIX: document.getElementById('pix-panel'),
    CARD: document.getElementById('card-panel'),
    CASH: document.getElementById('cash-panel')
  };
  form.querySelectorAll('[name="payment_method"]').forEach((radio) => radio.addEventListener('change', () => {
    Object.entries(paymentPanels).forEach(([key, panel]) => { if (panel) panel.hidden = key !== radio.value; });
  }));

  document.getElementById('apply-coupon')?.addEventListener('click', async () => {
    const code = document.getElementById('coupon-code').value.trim();
    if (!code) { couponFeedback.textContent = 'Digite um código.'; return; }
    try {
      const data = await window.postJSON('/api/cupons/validar', { code });
      discount = data.discount;
      couponFeedback.textContent = data.message;
      couponFeedback.classList.remove('error-text');
      updateTotal();
      window.showToast(data.message);
    } catch (error) {
      discount = 0;
      couponFeedback.textContent = error.message;
      couponFeedback.classList.add('error-text');
      updateTotal();
    }
  });

  const cardNumber = document.getElementById('card-number');
  const cardExpiry = document.getElementById('card-expiry');
  const cardCvv = document.getElementById('card-cvv');
  cardNumber?.addEventListener('input', () => {
    const digits = cardNumber.value.replace(/\D/g, '').slice(0, 16);
    cardNumber.value = digits.replace(/(\d{4})(?=\d)/g, '$1 ');
  });
  cardExpiry?.addEventListener('input', () => {
    const digits = cardExpiry.value.replace(/\D/g, '').slice(0, 4);
    cardExpiry.value = digits.length > 2 ? `${digits.slice(0, 2)}/${digits.slice(2)}` : digits;
  });
  cardCvv?.addEventListener('input', () => { cardCvv.value = cardCvv.value.replace(/\D/g, '').slice(0, 4); });

  function luhnValid(value) {
    const digits = value.replace(/\D/g, '');
    if (digits.length < 13 || digits.length > 19) return false;
    let sum = 0;
    let doubleDigit = false;
    for (let i = digits.length - 1; i >= 0; i -= 1) {
      let digit = Number(digits[i]);
      if (doubleDigit) { digit *= 2; if (digit > 9) digit -= 9; }
      sum += digit;
      doubleDigit = !doubleDigit;
    }
    return sum % 10 === 0;
  }
  function updateCashChange() {
    if (!cashChangeInput || !cashChangeFeedback) return;
    const raw = cashChangeInput.value.trim().replace(/\./g, '').replace(',', '.');
    if (!raw) { cashChangeFeedback.textContent = 'Informe o valor para calcular o troco.'; return; }
    const paid = Number(raw);
    if (!Number.isFinite(paid) || paid <= 0) { cashChangeFeedback.textContent = 'Informe um valor válido.'; return; }
    if (paid < currentTotal) { cashChangeFeedback.textContent = `Faltam ${money(currentTotal - paid)} para completar o pagamento.`; return; }
    cashChangeFeedback.textContent = `Troco: ${money(paid - currentTotal)}.`;
  }
  cashChangeInput?.addEventListener('input', updateCashChange);

  form.addEventListener('submit', (event) => {
    if (selectedOrderType() === 'DELIVERY' && shipping === null) {
      event.preventDefault();
      window.showToast('Informe um endereço dentro da área de entrega.', 'error');
      return;
    }
    const method = form.querySelector('[name="payment_method"]:checked')?.value;
    if (method === 'CARD') {
      if (!luhnValid(cardNumber.value) || !/^\d{2}\/\d{2}$/.test(cardExpiry.value) || cardCvv.value.length < 3) {
        event.preventDefault();
        window.showToast('Confira os dados do cartão demonstrativo.', 'error');
      } else {
        const [month, year] = cardExpiry.value.split('/').map(Number);
        const now = new Date();
        const currentYear = now.getFullYear() % 100;
        if (month < 1 || month > 12 || year < currentYear || (year === currentYear && month < now.getMonth() + 1)) {
          event.preventDefault();
          window.showToast('A validade do cartão está vencida ou incorreta.', 'error');
        }
      }
    }
  });
})();
