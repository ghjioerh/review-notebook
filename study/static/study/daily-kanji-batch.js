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

function syncCount() {
  const current = rows.children.length;
  total.value = String(current);
  count.value = String(current);
  addOne.disabled = current >= maxCount;
  removeOne.disabled = current <= minCount;
}

function resizeRows(requested) {
  const current = rows.children.length;
  if (!Number.isInteger(requested) || requested < minCount || requested > maxCount) {
    syncCount();
    status.textContent = `${minCount}~${maxCount} 사이의 전체 칸 수를 입력해 주세요.`;
    return;
  }
  if (requested < current) {
    const removed = Array.from(rows.children).slice(requested);
    const hasAnswers = removed.some((row) =>
      Array.from(row.querySelectorAll('input[type="text"]')).some((field) => field.value.trim()),
    );
    if (hasAnswers && !window.confirm('줄이는 칸에 입력한 내용이 있어요. 이 입력을 지울까요?')) {
      syncCount();
      status.textContent = `입력 칸 ${current}개`;
      return;
    }
    for (const row of removed) row.remove();
  } else if (requested > current) {
    const addition = document.createElement('template');
    const markup = [];
    for (let index = current; index < requested; index += 1) {
      markup.push(template.innerHTML.replaceAll('__prefix__', index).replaceAll('__row_number__', index + 1));
    }
    addition.innerHTML = markup.join('');
    rows.append(addition.content);
  }
  syncCount();
  status.textContent = `입력 칸 ${requested}개`;
}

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
