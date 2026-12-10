(() => {
  const form = document.getElementById('pos-form');
  const itemsContainer = document.getElementById('pos-items');
  const itemTemplate = document.getElementById('pos-item-template');
  const addItemButton = document.getElementById('pos-add-item');
  const itemsJson = document.getElementById('pos-items-json');
  const orderType = document.getElementById('pos-order-type');
  const addressFields = document.getElementById('pos-address-fields');
  if (!form || !itemsContainer || !itemTemplate) return;

  function refreshItemNumbers() {
    itemsContainer.querySelectorAll('.pos-item-row').forEach((row, index) => {
      row.querySelector('.pos-item-number').textContent = `Item ${index + 1}`;
      row.querySelector('.pos-remove-item').hidden = itemsContainer.children.length === 1;
    });
  }

  function configureItem(row) {
    const product = row.querySelector('.pos-product');
    const pizzaFields = row.querySelector('.pos-pizza-fields');
    const size = row.querySelector('.pos-size');
    const secondFlavor = row.querySelector('.pos-second-flavor');
    const crust = row.querySelector('.pos-crust');
    product.addEventListener('change', () => {
      const isPizza = product.selectedOptions[0]?.dataset.type === 'PIZZA';
      pizzaFields.hidden = !isPizza;
      size.required = isPizza;
      [size, secondFlavor, crust].forEach((field) => { field.disabled = !isPizza; });
    });
    row.querySelector('.pos-remove-item').addEventListener('click', () => {
      row.remove();
      refreshItemNumbers();
    });
  }

  function addItem() {
    const row = itemTemplate.content.firstElementChild.cloneNode(true);
    itemsContainer.appendChild(row);
    configureItem(row);
    refreshItemNumbers();
  }
  addItemButton.addEventListener('click', addItem);
  addItem();

  orderType.addEventListener('change', () => { addressFields.hidden = orderType.value !== 'DELIVERY'; });
  form.addEventListener('submit', (event) => {
    const items = [];
    let invalid = false;
    itemsContainer.querySelectorAll('.pos-item-row').forEach((row) => {
      const product = row.querySelector('.pos-product');
      const type = product.selectedOptions[0]?.dataset.type;
      const quantity = Number(row.querySelector('.pos-quantity').value);
      const size = row.querySelector('.pos-size');
      if (!product.value || !Number.isInteger(quantity) || quantity < 1 || quantity > 30 || (type === 'PIZZA' && !size.value)) {
        invalid = true;
        return;
      }
      const secondFlavor = row.querySelector('.pos-second-flavor').value;
      if (type === 'PIZZA' && secondFlavor && secondFlavor === product.value) {
        invalid = true;
        return;
      }
      items.push({
        product_id: Number(product.value),
        quantity,
        size_id: type === 'PIZZA' ? Number(size.value) : null,
        second_product_id: type === 'PIZZA' && secondFlavor ? Number(secondFlavor) : null,
        crust_id: type === 'PIZZA' && row.querySelector('.pos-crust').value ? Number(row.querySelector('.pos-crust').value) : null
      });
    });
    if (invalid || !items.length) {
      event.preventDefault();
      window.showToast('Revise produtos, tamanhos e quantidades. O segundo sabor deve ser diferente do primeiro.', 'error');
      return;
    }
    itemsJson.value = JSON.stringify(items);
  });
})();
