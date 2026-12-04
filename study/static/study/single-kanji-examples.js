const add = document.getElementById('single-example-add');
const rows = document.getElementById('single-example-rows');
const template = document.getElementById('single-example-template');
const total = document.getElementById('id_examples-TOTAL_FORMS');
const max = Number(add.dataset.max);

function syncExampleForms() {
  total.value = String(rows.children.length);
  add.disabled = rows.children.length >= max;
}

add.addEventListener('click', () => {
  const index = rows.children.length;
  if (index >= max) return;
  const row = document.createElement('template');
  row.innerHTML = template.innerHTML.replaceAll('__prefix__', index).replaceAll('__row_number__', index + 1);
  rows.append(row.content);
  syncExampleForms();
  rows.lastElementChild.querySelector('input').focus();
});
syncExampleForms();
add.hidden = false;
