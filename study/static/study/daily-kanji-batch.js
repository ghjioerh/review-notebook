const controls = document.getElementById('batch-controls');
const total = document.getElementById('id_form-TOTAL_FORMS');
const rows = document.getElementById('batch-rows');
const template = document.getElementById('batch-row-template');
const count = document.getElementById('batch-count');
const status = document.getElementById('batch-status');
const addOne = document.getElementById('batch-add-one');
const removeOne = document.getElementById('batch-remove-one');
const applyCount = document.getElementById('batch-apply-count');
const minCount = Number(count.min);
const maxCount = Number(count.max);
const formIndexAttributes = ['name', 'id', 'for', 'aria-controls', 'aria-describedby', 'aria-labelledby'];
const formIndexSelector = formIndexAttributes.map((attribute) => `[${attribute}]`).join(',');

function syncCount() {
  const current = rows.children.length;
  total.value = String(current);
  count.value = String(current);
  addOne.disabled = current >= maxCount;
  removeOne.disabled = current <= minCount;
  for (const button of rows.querySelectorAll('[data-batch-row-remove]')) {
    button.hidden = false;
    button.disabled = current <= minCount;
  }
  return current;
}

function removeRows(removed) {
  const hasAnswers = removed.some((row) =>
    Array.from(row.querySelectorAll('input[type="text"]')).some((field) => field.value.trim()),
  );
  if (hasAnswers && !window.confirm('지우려는 행에 입력한 내용이 있어요. 이 입력을 지울까요?')) {
    return false;
  }
  for (const row of removed) row.remove();
  return true;
}

function renumberRows() {
  for (const [index, row] of Array.from(rows.children).entries()) {
    row.querySelector('legend').textContent = `${index + 1}번째 한자`;
    for (const element of row.querySelectorAll(formIndexSelector)) {
      for (const attribute of formIndexAttributes) {
        const value = element.getAttribute(attribute);
        if (value?.includes('form-')) {
          element.setAttribute(attribute, value.replace(/form-\d+-/g, `form-${index}-`));
        }
      }
    }
  }
}

function resizeRows(requested) {
  const current = rows.children.length;
  if (!Number.isInteger(requested) || requested < minCount || requested > maxCount) {
    syncCount();
    status.textContent = `${minCount}~${maxCount} 사이의 전체 칸 수를 입력해 주세요.`;
    return;
  }
  if (requested < current) {
    removeRows(Array.from(rows.children).slice(requested));
  } else if (requested > current) {
    const addition = document.createElement('template');
    const markup = [];
    for (let index = current; index < requested; index += 1) {
      markup.push(template.innerHTML.replaceAll('__prefix__', index).replaceAll('__row_number__', index + 1));
    }
    addition.innerHTML = markup.join('');
    rows.append(addition.content);
  }
  status.textContent = `입력 칸 ${syncCount()}개`;
}

rows.addEventListener('click', (event) => {
  const button = event.target.closest('[data-batch-row-remove]');
  if (!button || rows.children.length <= minCount) return;
  const row = button.closest('.batch-row');
  const adjacent = row.nextElementSibling ?? row.previousElementSibling;
  if (!removeRows([row])) return;
  renumberRows();
  status.textContent = `입력 칸 ${syncCount()}개`;
  adjacent.querySelector('input[type="text"]').focus({ preventScroll: true });
});

addOne.addEventListener('click', () => resizeRows(rows.children.length + 1));
removeOne.addEventListener('click', () => resizeRows(rows.children.length - 1));
applyCount.addEventListener('click', () => resizeRows(count.valueAsNumber));
count.addEventListener('keydown', (event) => {
  if (event.key === 'Enter') {
    event.preventDefault();
    resizeRows(count.valueAsNumber);
  }
});
syncCount();
controls.hidden = false;
